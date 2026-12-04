from django.db.models import Count, Q
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.responses import ok

from .models import (
    Faculty,
    Programme,
)
from .serializers import (
    EligibilityCheckSerializer,
    FacultySerializer,
    ProgrammeDetailSerializer,
    ProgrammeListSerializer,
)


class FacultyListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = FacultySerializer
    queryset = Faculty.objects.annotate(programmes_count=Count("programmes")).order_by("name")


class ProgrammeListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = ProgrammeListSerializer

    def get_queryset(self):
        qs = Programme.objects.filter(is_active=True).select_related("faculty")
        q = self.request.query_params.get("q")
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(code__icontains=q) | Q(description__icontains=q))

        faculty_id = self.request.query_params.get("faculty")
        if faculty_id:
            qs = qs.filter(faculty_id=faculty_id)

        level = self.request.query_params.get("award_level")
        if level:
            qs = qs.filter(award_level__iexact=level)

        mode = self.request.query_params.get("mode")
        if mode:
            qs = qs.filter(study_modes__icontains=mode)

        return qs


class ProgrammeDetailView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = ProgrammeDetailSerializer
    queryset = Programme.objects.filter(is_active=True).prefetch_related("requirements", "tuition_fees")
    lookup_field = "pk"


class ProgrammeDetailByCodeView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, code):
        try:
            prog = Programme.objects.filter(is_active=True).prefetch_related("requirements", "tuition_fees").get(code__iexact=code)
            return ok(ProgrammeDetailSerializer(prog).data)
        except Programme.DoesNotExist:
            return Response({"success": False, "message": f"Programme '{code}' not found"}, status=404)


class EligibilityCheckView(APIView):
    """Calculates eligibility for academic programmes based on Ugandan admissions criteria."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = EligibilityCheckSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        entry_type = data["entry_type"]
        user_passes = data["principal_passes"]
        user_points = data.get("points", 0.0)
        user_subjects = [s.strip().lower() for s in data.get("subjects", [])]
        award_filter = data.get("award_level")

        qs = Programme.objects.filter(is_active=True).prefetch_related("requirements", "tuition_fees", "faculty")
        if award_filter:
            qs = qs.filter(award_level=award_filter)

        results = []

        for prog in qs:
            reqs = prog.requirements.filter(entry_type=entry_type)
            if not reqs.exists():
                reqs = prog.requirements.all()

            matched_req = reqs.first()
            min_passes = matched_req.min_principal_passes if matched_req else (2 if prog.award_level == Programme.AwardLevel.BACHELOR else 1)
            min_pts = float(matched_req.min_points) if matched_req else 0.0
            essential = [s.lower() for s in (matched_req.essential_subjects if matched_req else [])]

            status = "ELIGIBLE"
            reasons = []

            # Check passes
            if user_passes < min_passes:
                status = "INELIGIBLE"
                reasons.append(f"Requires at least {min_passes} principal passes; you indicated {user_passes}.")
            elif user_points > 0 and min_pts > 0 and user_points < min_pts:
                status = "POTENTIALLY_ELIGIBLE"
                reasons.append(f"Estimated cut-off is {min_pts} points; your current points are {user_points}.")

            # Check essential subjects
            if essential and user_subjects:
                missing_essential = [subj for subj in essential if not any(subj in u for u in user_subjects)]
                if missing_essential:
                    if status == "ELIGIBLE":
                        status = "POTENTIALLY_ELIGIBLE"
                    reasons.append(f"Essential subject(s) not matched: {', '.join(missing_essential).title()}.")

            if not reasons:
                reasons.append("You meet the standard academic criteria for direct admission.")

            results.append({
                "programme_id": prog.id,
                "code": prog.code,
                "name": prog.name,
                "faculty": prog.faculty.name,
                "award_level": prog.award_level,
                "duration": f"{prog.study_duration_years} Years",
                "study_modes": prog.study_modes,
                "status": status,
                "reasons": reasons,
                "min_principal_passes": min_passes,
                "essential_subjects": matched_req.essential_subjects if matched_req else [],
            })

        order_map = {"ELIGIBLE": 1, "POTENTIALLY_ELIGIBLE": 2, "INELIGIBLE": 3}
        results.sort(key=lambda r: (order_map.get(r["status"], 4), r["name"]))

        return ok({
            "criteria_evaluated": {
                "entry_type": entry_type,
                "principal_passes": user_passes,
                "points": user_points,
                "subjects": data.get("subjects", []),
            },
            "eligible_count": sum(1 for r in results if r["status"] == "ELIGIBLE"),
            "total_evaluated": len(results),
            "results": results,
        })
