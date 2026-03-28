"""Authentication: JWT Supabase validation and org-based permission check."""
import json
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from supabase import create_client, Client

from api.config import API_KEY, JWT_SECRET, SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY

# Optional API Key for integrators
_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
_bearer = HTTPBearer(auto_error=False)


def _get_supabase_admin() -> Client:
    """Supabase client with service role (for server-side auth checks)."""
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)


def _decode_supabase_jwt(token: str) -> dict:
    """Decode and verify Supabase JWT; return payload or raise."""
    if not JWT_SECRET:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="JWT_SECRET not configured",
        )
    try:
        payload = jwt.decode(
            token,
            JWT_SECRET,
            algorithms=["HS256"],
            options={"verify_aud": False, "verify_iss": False},
        )
        return payload
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )


def get_current_user_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    api_key: Annotated[str | None, Depends(_api_key_header)],
) -> str:
    """
    Dependency: require Bearer JWT or X-API-Key.
    Returns user_id (sub from JWT) for JWT; for API Key we don't have a user, so we use a sentinel.
    """
    # API Key: accept as authenticated (no user_id for org check; caller may restrict by config)
    if API_KEY and api_key and api_key == API_KEY:
        # Use special value so routes can allow API Key for download/jobs (optional policy)
        return "__api_key__"

    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header or X-API-Key",
        )
    payload = _decode_supabase_jwt(credentials.credentials)
    sub = payload.get("sub")
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing sub",
        )
    return sub


def get_user_org_ids(user_id: str) -> list[UUID]:
    """Return list of org_id the user belongs to (from memberships)."""
    if user_id == "__api_key__":
        return []  # API Key has no org membership
    supabase = _get_supabase_admin()
    r = supabase.table("memberships").select("org_id").eq("user_id", user_id).execute()
    if not r.data:
        return []
    return [UUID(row["org_id"]) for row in r.data]


def check_config_org(user_id: str, config_id: str) -> None:
    """
    Verify that the config's company belongs to an org the user is in.
    Raises 403 if not allowed.
    """
    if user_id == "__api_key__":
        return  # Allow API Key (optional: could restrict by config later)
    supabase = _get_supabase_admin()
    cfg = (
        supabase.table("company_dfe_config")
        .select("company_id, companies(org_id)")
        .eq("id", config_id)
        .limit(1)
        .execute()
    )
    if not cfg.data or len(cfg.data) == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config not found")
    row = cfg.data[0]
    company = row.get("companies")
    if not company:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Config company not found")
    org_id = company.get("org_id")
    if not org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Company has no org")
    org_ids = get_user_org_ids(user_id)
    if UUID(org_id) not in org_ids:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed for this config")


def check_report_org(user_id: str, report_id: str, table: str = "nfse_download_reports") -> None:
    """
    Verify that the report belongs to an org the user is in.
    Raises 403 if not allowed.
    table: tabela de relatórios a consultar (nfse_download_reports, nfe_download_reports, cte_download_reports).
    """
    if user_id == "__api_key__":
        return
    supabase = _get_supabase_admin()
    r = (
        supabase.table(table)
        .select("org_id")
        .eq("id", report_id)
        .limit(1)
        .execute()
    )
    if not r.data or len(r.data) == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    org_id = r.data[0].get("org_id")
    if not org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Report has no org")
    org_ids = get_user_org_ids(user_id)
    if UUID(org_id) not in org_ids:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed for this report")
