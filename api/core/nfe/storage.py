"""
Upload NF-e / NFC-e para bucket Supabase document-delivery.

Caminhos:
  NF-e  (mod=55): {org_id}/{company_id}/nfe/{ano}/{mes}/{filename}
  NFC-e (mod=65): {org_id}/{company_id}/nfce/{ano}/{mes}/{filename}
"""
import re
from datetime import datetime

from supabase import Client

BUCKET = "document-delivery"


def build_nfe_storage_path(
    org_id: str,
    company_id: str,
    mod: str,
    emission_date: str,
    filename: str,
) -> str:
    """Constrói o caminho de storage para NF-e ou NFC-e."""
    tipo = "nfce" if mod == "65" else "nfe"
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
    return f"{org_id}/{company_id}/{tipo}/{ano}/{mes}/{safe_name}"


def upload_nfe_file(
    supabase: Client,
    org_id: str,
    company_id: str,
    mod: str,
    content: bytes,
    filename: str,
    emission_date: str,
    file_type: str = "xml",
) -> str:
    """Faz upload de um arquivo NF-e / NFC-e. Retorna o storage path."""
    path = build_nfe_storage_path(org_id, company_id, mod, emission_date, filename)
    content_type = "application/pdf" if file_type == "pdf" else "application/xml"
    try:
        supabase.storage.from_(BUCKET).upload(
            path, content, {"content-type": content_type, "upsert": "true"}
        )
    except Exception as e:
        raise RuntimeError(f"Erro ao enviar {filename}: {e}") from e
    return path
