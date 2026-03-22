"""
Insert into nfse_download_reports and nfse_download_files.
Update company_dfe_config.last_nsu.

Onde os registros são salvos (Supabase/Postgres):
  - nfse_download_reports: resumo por execução (período, total de arquivos, valor)
  - nfse_download_files: cada arquivo com storage_path, nfse_number, emission_date, value, nsu
  - company_dfe_config.last_nsu: último NSU processado

Consulte no Supabase Dashboard ou na aba Relatórios da página Download DFe.
"""
from datetime import datetime
from typing import Any

from supabase import Client


def _compute_period(uploaded: list[dict]) -> tuple[str, str]:
    dates = [u["parsed"]["dataEmissao"] for u in uploaded if u["parsed"].get("dataEmissao")]
    if not dates:
        today = datetime.now().strftime("%Y-%m-%d")
        return today, today
    dates.sort()
    return dates[0], dates[-1]


def _compute_total_value(uploaded: list[dict]) -> float:
    total = sum(u["parsed"].get("valor", 0) or 0 for u in uploaded)
    return round(total, 2)


def create_report(
    supabase: Client,
    company_id: str,
    org_id: str,
    started_at: datetime,
    finished_at: datetime,
    uploaded: list[dict],
    status: str = "sucesso",
    error_message: str | None = None,
) -> str:
    """
    uploaded: list of {
        "storage_path": str,
        "parsed": {"numero": str, "dataEmissao": str, "valor": float, "nsu": int},
        "file_type": "xml" | "pdf",
    }
    Returns report id.
    """
    period_start, period_end = _compute_period(uploaded)
    total_value = _compute_total_value(uploaded)

    report_res = (
        supabase.table("nfse_download_reports")
        .insert(
            {
                "company_id": company_id,
                "org_id": org_id,
                "started_at": started_at.isoformat(),
                "finished_at": finished_at.isoformat(),
                "status": status,
                "period_start": period_start,
                "period_end": period_end,
                "total_files": len(uploaded),
                "total_value": total_value,
                "error_message": error_message,
            }
        )
        .execute()
    )

    report_id = report_res.data[0]["id"] if report_res.data else None
    if not report_id:
        raise RuntimeError("Erro ao criar relatório")

    if uploaded:
        file_rows = [
            {
                "report_id": report_id,
                "company_id": company_id,
                "file_type": u["file_type"],
                "storage_path": u["storage_path"],
                "nfse_number": u["parsed"].get("numero"),
                "emission_date": u["parsed"].get("dataEmissao"),
                "value": u["parsed"].get("valor", 0) or 0,
                "nsu": u["parsed"].get("nsu"),
            }
            for u in uploaded
        ]
        supabase.table("nfse_download_files").insert(file_rows).execute()

    return report_id


def update_last_nsu(supabase: Client, config_id: str, last_nsu: int) -> None:
    """Update company_dfe_config.last_nsu."""
    supabase.table("company_dfe_config").update({"last_nsu": last_nsu}).eq(
        "id", config_id
    ).execute()
