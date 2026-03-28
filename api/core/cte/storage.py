"""
Upload CT-e para bucket Supabase document-delivery.

Caminho: {org_id}/{company_id}/cte/{ano}/{mes}/{filename}
"""
import re
from datetime import datetime

from supabase import Client

BUCKET = "document-delivery"


def build_cte_storage_path(
    org_id: str,
    company_id: str,
    emission_date: str,
    filename: str,
) -> str:
    """Constrói o caminho de storage para CT-e."""
    ano = ""
    mes = "01"
    if emission_date:
        parts = re.split(r"[-/]", emission_date)
        if len(parts) >= 1:
            ano = parts[0]
        if len(parts) >= 2:
            mes = str(parts[1]).zfill(2)
    if not ano:
        now = datetime.now()
        ano = str(now.year)
        mes = f"{now.month:02d}"
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", filename)
    return f"{org_id}/{company_id}/cte/{ano}/{mes}/{safe_name}"


def upload_cte_file(
    supabase: Client,
    org_id: str,
    company_id: str,
    content: bytes,
    filename: str,
    emission_date: str,
) -> str:
    """Faz upload de CT-e. Retorna o storage path."""
    path = build_cte_storage_path(org_id, company_id, emission_date, filename)
    try:
        supabase.storage.from_(BUCKET).upload(
            path, content, {"content-type": "application/xml", "upsert": "true"}
        )
    except Exception as e:
        raise RuntimeError(f"Erro ao enviar {filename}: {e}") from e
    return path
