"""Criar relatórios CT-e em cte_download_reports e cte_download_files."""
from datetime import datetime

from supabase import Client


def create_cte_report(
    supabase: Client,
    company_id: str,
    org_id: str,
    status: str,
    uploaded: list[dict],
    error_message: str | None,
    started_at: datetime,
    finished_at: datetime,
) -> str:
    """Insere relatório e arquivos CT-e. Retorna report_id."""
    dates = sorted(f.get("emission_date") for f in uploaded if f.get("emission_date"))
    period_start = dates[0] if dates else started_at.strftime("%Y-%m-%d")
    period_end = dates[-1] if dates else started_at.strftime("%Y-%m-%d")
    total_value = sum((f.get("value") or 0) for f in uploaded)

    report = {
        "company_id": company_id,
        "org_id": org_id,
        "mod": "57",
        "started_at": started_at.isoformat(),
        "finished_at": finished_at.isoformat(),
        "status": status,
        "period_start": period_start,
        "period_end": period_end,
        "total_files": len(uploaded),
        "total_value": total_value,
        "error_message": error_message,
    }
    r = supabase.table("cte_download_reports").insert(report).execute()
    if not r.data or len(r.data) == 0:
        raise RuntimeError("Falha ao inserir cte_download_reports")
    report_id = r.data[0]["id"]

    for f in uploaded:
        row = {
            "report_id": report_id,
            "company_id": company_id,
            "file_type": "xml",
            "storage_path": f.get("storage_path", ""),
            "cte_number": f.get("cte_number"),
            "chave": f.get("chave"),
            "emission_date": f.get("emission_date"),
            "value": f.get("value"),
            "nsu": f.get("nsu"),
            "situacao": f.get("situacao"),
            "emitente_cnpj": f.get("emitente_cnpj"),
            "emitente_nome": f.get("emitente_nome"),
            "tomador_cnpj": f.get("tomador_cnpj"),
            "tomador_nome": f.get("tomador_nome"),
            "tipo_cte": f.get("tipo_cte"),
        }
        supabase.table("cte_download_files").insert(row).execute()

    return report_id


def update_cte_last_nsu(supabase: Client, config_id: str, last_nsu: str) -> None:
    """Atualiza last_nsu em company_dfe_config."""
    supabase.table("company_dfe_config").update({"last_nsu": last_nsu}).eq("id", config_id).execute()
