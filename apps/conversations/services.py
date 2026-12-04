from rest_framework.exceptions import NotFound

from .models import ChatSession


def owner_filter(request) -> dict | None:
    """Sessions belong to the signed-in user or to the current guest session, nobody else."""
    if request.user.is_authenticated:
        return {"user": request.user}
    guest_id = request.session.get("guest_id")
    return {"guest_id": guest_id} if guest_id else None


def sessions_for(request):
    owner = owner_filter(request)
    return ChatSession.objects.filter(is_deleted=False, **owner) if owner else ChatSession.objects.none()


def resolve_session(request, public_id=None) -> ChatSession:
    """The caller's session with this id, or a new one. Someone else's session looks like it does not exist."""
    if public_id:
        session = sessions_for(request).filter(public_id=public_id).first()
        if session is None:
            raise NotFound("Conversation not found.")
        return session
    if request.user.is_authenticated:
        return ChatSession.objects.create(user=request.user)
    return ChatSession.objects.create(guest_id=request.session["guest_id"])
