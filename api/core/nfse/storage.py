"""
Upload NFS-e files to Supabase document-delivery bucket.

Onde os arquivos são salvos:
  Bucket: document-delivery
  Caminho: {org_id}/{company_id}/nfse/{ano}/{mes}/{filename}
  Ex.: abc123/xyz789/nfse/2023/11/NFS-e_2023-11_43149022....xml

Acesse no Supabase Dashboard > Storage > document-delivery.
"""
import re
from supabase import create_client, Client


BUCKET = "document-delivery"


def build_nfse_storage_path(
    org_id: str, company_id: str, emission_date: str, filename: str
) -> str:
    """Build storage path: {org_id}/{company_id}/nfse/{ano}/{mes}/{filename}"""
    ano = ""
    mes = "01"
    if emission_date:
        parts = re.split(r"[-/]", emission_date)
        if len(parts) >= 1:
            ano = parts[0]
        if len(parts) >= 2:
            mes = str(parts[1]).zfill(2)
    if not ano:
        from datetime import datetime

        now = datetime.now()
        ano = str(now.year)
        mes = f"{now.month:02d}"
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", filename)
    return f"{org_id}/{company_id}/nfse/{ano}/{mes}/{safe_name}"


def upload_nfse_file(
    supabase: Client,
    org_id: str,
    company_id: str,
    content: bytes,
    filename: str,
    emission_date: str,
    file_type: str = "xml",
) -> str:
    """Upload a single NFS-e file. Returns storage path."""
    path = build_nfse_storage_path(org_id, company_id, emission_date, filename)
    content_type = "application/pdf" if file_type == "pdf" else "application/xml"
    try:
        # file_options: content-type como string; upsert como "true" evita erro de header bool
        supabase.storage.from_(BUCKET).upload(
            path, content, {"content-type": content_type, "upsert": "true"}
        )
    except Exception as e:
        raise RuntimeError(f"Erro ao enviar {filename}: {e}") from e
    return path
