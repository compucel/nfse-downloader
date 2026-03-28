"""Criar relatórios NF-e / NFC-e em nfe_download_reports e nfe_download_files."""
from datetime import datetime

from supabase import Client


def create_nfe_report(
    supabase: Client,
    company_id: str,
    org_id: str,
    mod: str,
    status: str,
    uploaded: list[dict],
    error_message: str | None,
    started_at: datetime,
    finished_at: datetime,
) -> str:
    """Insere relatório e arquivos. Retorna report_id."""
    dates = sorted(f.get("emission_date") for f in uploaded if f.get("emission_date"))
    period_start = dates[0] if dates else started_at.strftime("%Y-%m-%d")
    period_end = dates[-1] if dates else started_at.strftime("%Y-%m-%d")
    total_value = sum((f.get("value") or 0) for f in uploaded)

    report = {
        "company_id": company_id,
        "org_id": org_id,
        "mod": mod,
        "started_at": started_at.isoformat(),
        "finished_at": finished_at.isoformat(),
        "status": status,
        "period_start": period_start,
        "period_end": period_end,
        "total_files": len(uploaded),
        "total_value": total_value,
        "error_message": error_message,
    }
    r = supabase.table("nfe_download_reports").insert(report).execute()
    if not r.data or len(r.data) == 0:
        raise RuntimeError("Falha ao inserir nfe_download_reports")
    report_id = r.data[0]["id"]

    for f in uploaded:
        row = {
            "report_id": report_id,
            "company_id": company_id,
            "file_type": f.get("file_type", "xml"),
            "storage_path": f.get("storage_path", ""),
            "nfe_number": f.get("nfe_number"),
            "chave": f.get("chave"),
            "emission_date": f.get("emission_date"),
            "value": f.get("value"),
            "nsu": f.get("nsu"),
            "situacao": f.get("situacao"),
            "municipio_emitente": f.get("municipio_emitente"),
            "emitente_cnpj": f.get("emitente_cnpj"),
            "emitente_nome": f.get("emitente_nome"),
            "destinatario_cnpj_cpf": f.get("destinatario_cnpj_cpf"),
            "destinatario_nome": f.get("destinatario_nome"),
            "tipo_nf": f.get("tipo_nf"),
        }
        supabase.table("nfe_download_files").insert(row).execute()

    return report_id


def update_nfe_last_nsu(supabase: Client, config_id: str, last_nsu: str) -> None:
    """Atualiza last_nsu em company_dfe_config."""
    supabase.table("company_dfe_config").update({"last_nsu": last_nsu}).eq("id", config_id).execute()
