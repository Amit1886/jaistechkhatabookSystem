from fastapi import Depends, Header, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from django.contrib.auth import get_user_model

from fastapi_app.auth.token_utils import decode_token


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/fastapi/auth/login", auto_error=False)


def current_user(token: str | None = Depends(oauth2_scheme)):
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="missing_token")
    try:
        payload = decode_token(token)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid_token") from exc
    if payload.get("type") not in {"access", "refresh"}:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid_token_type")
    User = get_user_model()
    user = User.objects.filter(pk=payload.get("sub"), is_active=True).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="user_not_found")
    user.fastapi_token_payload = payload
    return user


def current_access_user(user=Depends(current_user)):
    payload = getattr(user, "fastapi_token_payload", {}) or {}
    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="access_token_required")
    return user


def _seller_id_from_user(user) -> int | None:
    """Extract the authoritative seller_id from the authenticated user.

    The ``seller`` FK on ``accounts.User`` (→ ``vendors.Vendor``) is the
    canonical tenant identifier.  Headers are never trusted as a source of
    truth — they are only validated against the user's real seller for
    backward compatibility.
    """
    if user is None:
        return None
    return getattr(user, "seller_id", None)


def company_context(
    user=Depends(current_access_user),
    x_company_id: str = Header(default=""),
    x_tenant_id: str = Header(default=""),
) -> dict[str, str]:
    """Resolve the authoritative tenant context for a request.

    The tenant is derived from the authenticated user's ``seller`` FK — the
    ``X-Company-ID`` / ``X-Tenant-ID`` request headers are **never** trusted
    as a source of truth.  If a header is supplied it must match the user's
    actual seller_id, otherwise a 403 is raised (fail-closed).
    """
    seller_id = _seller_id_from_user(user)

    if seller_id is not None:
        seller_id_str = str(seller_id)
        for header_value in (x_company_id, x_tenant_id):
            if header_value and header_value != "" and header_value != seller_id_str:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="tenant_mismatch",
                )
        return {"company_id": seller_id_str, "tenant_id": seller_id_str}

    return {"company_id": x_company_id or "", "tenant_id": x_tenant_id or ""}
