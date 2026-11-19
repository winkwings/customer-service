"""
Stand-ins for Portal platform helpers.

TODO-PORTAL: every function here is a placeholder. Replace each with the
Portal's own helper (names to be supplied by the company) - do not ship these.
  - portal_session_state  -> the Portal's session-state helper
  - check_session         -> the Portal's session contract (X-Levida-Session, 409)
  - make/read create token -> the Portal's signed one-time create_token helper
"""
import uuid

from django.core import signing
from django.http import HttpResponse

_SESSION_SALT = "customer_service.session-state"
_CREATE_SALT = "customer_service.create-token"
CREATE_TOKEN_MAX_AGE = 60 * 60 * 12  # 12 hours to finish a form


def portal_session_state(request):
    """A value tied to the signed-in user and session. A form opened as one user
    can't be submitted as another, or after signing out and back in."""
    key = request.session.session_key or ""
    return signing.Signer(salt=_SESSION_SALT).sign(f"{request.user.pk}:{key}").split(":")[-1]


def stale_session_response():
    """409 tells the page its session changed (Portal session contract)."""
    return HttpResponse(
        "Your sign-in changed in another tab. Reload the page and try again.",
        status=409,
        content_type="text/plain; charset=utf-8",
    )


def session_is_stale(request):
    """True when a POST/fetch was made under a different session than the current one."""
    sent = request.headers.get("X-Levida-Session") or request.POST.get("portal_session_state")
    return sent != portal_session_state(request)


def make_create_token(user):
    return signing.dumps({"u": user.pk, "n": uuid.uuid4().hex}, salt=_CREATE_SALT)


def read_create_token(token, user):
    """Return the nonce if the token is valid for this user, else None."""
    try:
        data = signing.loads(token or "", salt=_CREATE_SALT, max_age=CREATE_TOKEN_MAX_AGE)
    except signing.BadSignature:
        return None
    if data.get("u") != user.pk:
        return None
    return data.get("n")
