from django.db.models import Case, IntegerField, Q, Value, When
from rest_framework import generics, mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated

from apps.accounts.permissions import GuestOrAuthenticated
from apps.conversations import services as chat_services
from apps.core.responses import ok

from . import services
from .models import Department, SupportTicket
from .serializers import (
    CommentSerializer,
    DepartmentSerializer,
    TicketCreateSerializer,
    TicketDetailSerializer,
    TicketSerializer,
    TicketUpdateSerializer,
)
from .throttling import TicketActorThrottle, TicketIPThrottle

def _fresh(ticket):
    """Reload with its history. Not filtered by visibility: the person has just acted on this ticket."""
    return (SupportTicket.objects.select_related("department", "assigned_to")
            .prefetch_related("events__actor").get(pk=ticket.pk))


PRIORITY_RANK = Case(
    When(priority="URGENT", then=Value(0)), When(priority="HIGH", then=Value(1)),
    When(priority="NORMAL", then=Value(2)), default=Value(3), output_field=IntegerField(),
)
ORDERINGS = {"created_at", "-created_at", "updated_at", "-updated_at", "status", "-status"}


class DepartmentListView(generics.ListAPIView):
    """Departments a request can be sent to. No contact details are exposed."""

    permission_classes = [AllowAny]
    serializer_class = DepartmentSerializer
    pagination_class = None

    def get_queryset(self):
        services.ensure_default_departments()
        return Department.objects.filter(is_active=True)


class TicketViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    lookup_field = "public_id"
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        return [GuestOrAuthenticated()] if self.action == "create" else [IsAuthenticated()]

    def get_throttles(self):
        if self.action == "create":
            return [TicketActorThrottle(), TicketIPThrottle()]
        return super().get_throttles()

    def get_serializer_class(self):
        return TicketSerializer if self.action == "list" else TicketDetailSerializer

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "staff": services.is_staff(self.request.user)}

    def get_queryset(self):
        qs = services.visible_tickets(self.request.user)
        params = self.request.query_params
        if params.get("status"):
            if params["status"] not in SupportTicket.Status.values:
                raise ValidationError({"status": ["Unknown status."]})
            qs = qs.filter(status=params["status"])
        if params.get("q"):
            term = params["q"][:100]
            qs = qs.filter(Q(number__icontains=term) | Q(subject__icontains=term))
        if services.is_staff(self.request.user):
            if params.get("department"):
                qs = qs.filter(department__slug=params["department"])
            if params.get("priority"):
                qs = qs.filter(priority=params["priority"])
            assigned = params.get("assigned")
            if assigned == "me":
                qs = qs.filter(assigned_to=self.request.user)
            elif assigned == "unassigned":
                qs = qs.filter(assigned_to__isnull=True)
            elif assigned:
                qs = qs.filter(assigned_to__username=assigned)
            qs = qs.annotate(priority_rank=PRIORITY_RANK)
            ordering = params.get("ordering")
            qs = qs.order_by(ordering) if ordering in ORDERINGS else qs.order_by("priority_rank", "created_at")
        else:
            qs = qs.order_by("-created_at")
        return qs.prefetch_related("events__actor") if self.action == "retrieve" else qs

    def create(self, request):
        serializer = TicketCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        if not request.user.is_authenticated:
            missing = {f: ["This field is required."] for f in ("requester_name", "requester_email") if not data.get(f)}
            if missing:
                raise ValidationError(missing)
        session = None
        if data.get("session_id"):
            session = chat_services.sessions_for(request).filter(public_id=data["session_id"]).first()
            if session is None:
                raise NotFound("That conversation was not found.")
        ticket = services.create_ticket(user=request.user if request.user.is_authenticated else None,
                                        data=data, session=session)
        return ok({"public_id": str(ticket.public_id), "number": ticket.number, "status": ticket.status,
                   "department": ticket.department.name},
                  f"Your request {ticket.number} was sent to {ticket.department.name}. We emailed you a confirmation.",
                  status=201)

    def partial_update(self, request, public_id=None):
        ticket = self.get_object()
        serializer = TicketUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        ticket = services.update_ticket(
            ticket, request.user, status=data.get("status"), priority=data.get("priority"),
            department_slug=data.get("department"),
            assignee=(data.get("assigned_to") or None) if "assigned_to" in data else services.UNSET,
        )
        return ok(TicketDetailSerializer(_fresh(ticket), context=self.get_serializer_context()).data, "Ticket updated")

    @action(detail=True, methods=["post"])
    def comments(self, request, public_id=None):
        ticket = self.get_object()
        serializer = CommentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.add_comment(ticket, request.user, serializer.validated_data["body"],
                             serializer.validated_data["internal"])
        return ok(TicketDetailSerializer(_fresh(ticket), context=self.get_serializer_context()).data, "Reply added", status=201)

    @action(detail=True, methods=["post"], url_path="flag-for-faq")
    def flag_for_faq(self, request, public_id=None):
        """Escalation Desk Officers flag a recurring student ticket for Knowledge Base FAQ creation."""
        from rest_framework.exceptions import PermissionDenied
        from apps.knowledge_base.models import KnowledgeGap
        from apps.knowledge_base.text import normalize_text

        if not services.is_staff(request.user):
            raise PermissionDenied("Only support staff can flag tickets for FAQ creation.")
        ticket = self.get_object()
        question = (request.data.get("question") or ticket.subject or "").strip()[:500]
        norm = normalize_text(question) or question.lower()
        gap, created = KnowledgeGap.objects.get_or_create(
            language="en",
            normalized=norm,
            defaults={
                "question": question,
                "category_hint": ticket.department.name if ticket.department_id else "Support",
                "occurrences": 1,
                "notes": f"Flagged from Support Ticket {ticket.number} by @{request.user.username}",
            },
        )
        if not created:
            gap.occurrences += 1
            gap.notes = (gap.notes + f"\nAlso flagged from {ticket.number}").strip()
            gap.save(update_fields=["occurrences", "notes", "updated_at"])
        services._event(
            ticket,
            ticket.events.model.Kind.NOTE,
            actor=request.user,
            body=f"Flagged as recurring FAQ candidate (Gap #{gap.id}).",
            internal=True,
        )
        return ok({"gap_id": gap.id, "question": gap.question, "occurrences": gap.occurrences}, "Flagged for Knowledge Base FAQ creation", status=201)
