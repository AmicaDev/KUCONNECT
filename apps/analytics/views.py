from rest_framework.exceptions import ValidationError
from rest_framework.views import APIView

from apps.accounts.permissions import IsKnowledgeManager
from apps.core.responses import ok

from . import services


def _days(request) -> int:
    raw = request.query_params.get("days", "30")
    try:
        days = int(raw)
    except ValueError:
        raise ValidationError({"days": ["Use a whole number from 1 to 365."]}) from None
    if not 1 <= days <= 365:
        raise ValidationError({"days": ["Use a whole number from 1 to 365."]})
    return days


class _Analytics(APIView):
    """Aggregates for administrators and knowledge managers. No message text and no people."""

    permission_classes = [IsKnowledgeManager]
    service = None

    def get(self, request):
        return ok(type(self).service(_days(request)))


class OverviewView(_Analytics):
    service = staticmethod(services.overview)


class QuestionsView(_Analytics):
    service = staticmethod(services.questions)


class ChatsView(_Analytics):
    service = staticmethod(services.chats)


class AIPerformanceView(_Analytics):
    service = staticmethod(services.ai_performance)


class KnowledgeHealthView(_Analytics):
    service = staticmethod(services.knowledge_health)


class TicketSummaryView(_Analytics):
    service = staticmethod(services.ticket_summary)
