"""NF-e / NFC-e API routes: download, jobs, configs, reports."""
import calendar
import threading
import uuid
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from api.core.auth import check_config_org, check_report_org, get_current_user_id
from api.core.nfe_runner import run_nfe_download
from api.config import USE_JOBS_TABLE

router = APIRouter()

_nfe_jobs: dict[str, dict] = {}
_nfe_jobs_lock = threading.Lock()


def _get_supabase():
    from supabase import create_client
    from api.config import SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)


def _job_create(job_id: str, data: dict) -> None:
    if USE_JOBS_TABLE:
        supabase = _get_supabase()
        supabase.table("nfse_jobs").insert({
            "job_id": job_id,
            "config_id": data["config_id"],
            "status": data["status"],
            "report_id": data.get("report_id"),
            "total_files": data.get("total_files"),
            "error_message": data.get("error_message"),
            "started_at": data.get("started_at"),
            "finished_at": data.get("finished_at"),
        }).execute()
    else:
        with _nfe_jobs_lock:
            _nfe_jobs[job_id] = dict(data)


def _job_update(job_id: str, updates: dict) -> None:
    if USE_JOBS_TABLE:
        _get_supabase().table("nfse_jobs").update(updates).eq("job_id", job_id).execute()
    else:
        with _nfe_jobs_lock:
            if job_id in _nfe_jobs:
                _nfe_jobs[job_id].update(updates)


def _job_get(job_id: str) -> dict | None:
    if USE_JOBS_TABLE:
        r = _get_supabase().table("nfse_jobs").select("*").eq("job_id", job_id).limit(1).execute()
        if not r.data:
            return None
        row = r.data[0]
        return {k: row.get(k) for k in ("config_id", "status", "report_id", "total_files", "error_message", "started_at", "finished_at")}
    with _nfe_jobs_lock:
        return _nfe_jobs.get(job_id)


def _job_has_running(config_id: str) -> bool:
    if USE_JOBS_TABLE:
        r = _get_supabase().table("nfse_jobs").select("job_id").eq("config_id", config_id).eq("status", "running").limit(1).execute()
        return bool(r.data)
    with _nfe_jobs_lock:
        return any(j.get("config_id") == config_id and j.get("status") == "running" for j in _nfe_jobs.values())


class DownloadBody(BaseModel):
    config_id: str
    force: bool = False


@router.post("/download", status_code=status.HTTP_202_ACCEPTED)
def start_download(
    body: DownloadBody,
    user_id: Annotated[str, Depends(get_current_user_id)],
):
    """POST /api/nfe/download — inicia download NF-e ou NFC-e em background."""
    config_id = body.config_id
    if not config_id:
        raise HTTPException(status_code=400, detail="config_id required")
    check_config_org(user_id, config_id)

    if _job_has_running(config_id):
        raise HTTPException(status_code=409, detail="Download já em execução para esta config")

    if not body.force:
        supabase = _get_supabase()
        cfg_r = supabase.table("company_dfe_config").select("next_allowed_at").eq("id", config_id).limit(1).execute()
        if cfg_r.data:
            next_allowed_at = cfg_r.data[0].get("next_allowed_at")
            if next_allowed_at:
                from datetime import datetime, timezone
                try:
                    next_dt = datetime.fromisoformat(next_allowed_at.replace("Z", "+00:00"))
                    now = datetime.now(timezone.utc)
                    if next_dt > now:
                        remaining = int((next_dt - now).total_seconds())
                        raise HTTPException(
                            status_code=425,
                            detail={
                                "code": "RATE_LIMITED",
                                "next_allowed_at": next_allowed_at,
                                "remaining_seconds": remaining,
                                "message": f"SEFAZ bloqueou temporariamente (cStat 656). Próxima execução permitida em {next_dt.strftime('%d/%m/%Y %H:%M')} UTC ({remaining // 60} min restantes).",
                            },
                        )
                except HTTPException:
                    raise
                except Exception:
                    pass

    job_id = str(uuid.uuid4())
    _job_create(job_id, {"config_id": config_id, "status": "pending",
                          "report_id": None, "total_files": None,
                          "error_message": None, "started_at": None, "finished_at": None})

    def run():
        from datetime import datetime, timezone
        supabase = _get_supabase()
        _job_update(job_id, {"status": "running", "started_at": datetime.now(timezone.utc).isoformat()})
        logs: list[str] = []
        def _log(msg: str):
            print(f"[nfe-job {job_id[:8]}] {msg}", flush=True)
            logs.append(msg)
        result = run_nfe_download(supabase, config_id, write_callback=_log)
        _job_update(job_id, {
            "status": "success" if result["status"] == "success" else "error",
            "report_id": result.get("report_id"),
            "total_files": result.get("total_files", 0),
            "error_message": result.get("error_message"),
            "finished_at": result.get("finished_at"),
            "logs": logs,
        })

    threading.Thread(target=run).start()
    return {"job_id": job_id, "status": "pending"}


@router.get("/jobs/{job_id}")
def get_job(
    job_id: str,
    user_id: Annotated[str, Depends(get_current_user_id)],
):
    """GET /api/nfe/jobs/{job_id}"""
    job = _job_get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job não encontrado")
    check_config_org(user_id, job["config_id"])
    return {k: job.get(k) for k in ("status", "report_id", "total_files", "error_message", "started_at", "finished_at", "logs")}


@router.get("/configs")
def list_configs(
    user_id: Annotated[str, Depends(get_current_user_id)],
    org_id: str | None = None,
):
    """GET /api/nfe/configs — lista configs NF-e / NFC-e da org."""
    if user_id == "__api_key__":
        raise HTTPException(status_code=403, detail="JWT required for configs")
    from api.core.auth import get_user_org_ids
    org_ids = get_user_org_ids(user_id)
    if not org_ids:
        return []
    if org_id and UUID(org_id) not in org_ids:
        return []
    supabase = _get_supabase()
    filter_orgs = [org_id] if org_id else [str(o) for o in org_ids]
    companies_r = supabase.table("companies").select("id").in_("org_id", filter_orgs).execute()
    company_ids = [c["id"] for c in (companies_r.data or [])]
    if not company_ids:
        return []
    r = (
        supabase.table("company_dfe_config")
        .select("id, company_id, dfe_type, last_nsu, delay_seconds, timeout, is_active, ind_emit, ind_dest, companies(name, cnpj)")
        .in_("dfe_type", ["nfe", "nfce"])
        .eq("is_active", True)
        .in_("company_id", company_ids)
        .execute()
    )
    return r.data or []


def _last_day_of_month(yyyy_mm: str) -> str:
    if not yyyy_mm or len(yyyy_mm) < 7:
        return ""
    try:
        year, month = int(yyyy_mm[:4]), int(yyyy_mm[5:7])
        if 1 <= month <= 12:
            return f"{year}-{month:02d}-{calendar.monthrange(year, month)[1]}"
    except (ValueError, IndexError):
        pass
    return ""


@router.get("/reports")
def list_reports(
    user_id: Annotated[str, Depends(get_current_user_id)],
    org_id: str | None = None,
    company_id: str | None = None,
    competencia: str | None = None,
    data_inicial: str | None = None,
    data_final: str | None = None,
    tipo_nf: str | None = None,
    situacao: str | None = None,
    limit: int = 50,
    offset: int = 0,
):
    """GET /api/nfe/reports — lista relatórios NF-e / NFC-e com filtros. tipo_nf: 'entrada' | 'saida'."""
    if user_id == "__api_key__":
        raise HTTPException(status_code=403, detail="JWT required for reports")
    from api.core.auth import get_user_org_ids
    org_ids = get_user_org_ids(user_id)
    if not org_ids:
        return {"reports": [], "summary": {"total_files": 0, "total_value": 0.0}}
    supabase = _get_supabase()
    q = (
        supabase.table("nfe_download_reports")
        .select("id, company_id, org_id, mod, started_at, finished_at, status, period_start, period_end, total_files, total_value, error_message, companies(name)")
        .in_("org_id", [str(o) for o in org_ids])
        .order("started_at", desc=True)
        .limit(limit * 3)
    )
    if company_id:
        q = q.eq("company_id", company_id)
    r = q.execute()
    reports_all = r.data or []
    report_ids = [x["id"] for x in reports_all]

    if competencia:
        data_inicial = data_inicial or f"{competencia}-01"
        data_final = data_final or _last_day_of_month(competencia)

    has_file_filters = any([data_inicial, data_final, tipo_nf, situacao])
    if has_file_filters and report_ids:
        try:
            qf = supabase.table("nfe_download_files").select(
                "id, report_id, storage_path, nfe_number, chave, emission_date, value, nsu, situacao, emitente_cnpj, emitente_nome, destinatario_cnpj_cpf, destinatario_nome, tipo_nf"
            ).in_("report_id", report_ids)
            if data_inicial:
                qf = qf.gte("emission_date", data_inicial)
            if data_final:
                qf = qf.lte("emission_date", data_final)
            if situacao:
                qf = qf.eq("situacao", situacao)
            if tipo_nf and tipo_nf in ("entrada", "saida"):
                qf = qf.eq("tipo_nf", tipo_nf)
            files_r = qf.execute()
            files_list = files_r.data or []
            by_report: dict = {}
            total_files = 0
            total_value = 0.0
            for f in files_list:
                rid = f["report_id"]
                by_report.setdefault(rid, []).append(f)
                total_files += 1
                total_value += float(f.get("value") or 0)
            reports_all = [x for x in reports_all if x["id"] in by_report]
            for rep in reports_all:
                flist = by_report.get(rep["id"], [])
                rep["files"] = flist
                rep["total_files"] = len(flist)
                rep["total_value"] = round(sum(float(f.get("value") or 0) for f in flist), 2)
            summary = {"total_files": total_files, "total_value": round(total_value, 2)}
        except Exception:
            summary = {"total_files": sum(int(x.get("total_files") or 0) for x in reports_all),
                       "total_value": round(sum(float(x.get("total_value") or 0) for x in reports_all), 2)}
            for rep in reports_all:
                rep["files"] = []
    else:
        summary = {"total_files": sum(int(x.get("total_files") or 0) for x in reports_all),
                   "total_value": round(sum(float(x.get("total_value") or 0) for x in reports_all), 2)}
        for rep in reports_all:
            rep["files"] = []

    return {"reports": reports_all[offset: offset + limit], "summary": summary}


@router.get("/reports/{report_id}")
def get_report(
    report_id: str,
    user_id: Annotated[str, Depends(get_current_user_id)],
):
    """GET /api/nfe/reports/{report_id} — detalhes + arquivos."""
    check_report_org(user_id, report_id, table="nfe_download_reports")
    supabase = _get_supabase()
    r = supabase.table("nfe_download_reports").select("*, companies(name)").eq("id", report_id).limit(1).execute()
    if not r.data:
        raise HTTPException(status_code=404, detail="Relatório não encontrado")
    report = r.data[0]
    files_r = supabase.table("nfe_download_files").select(
        "id, storage_path, nfe_number, chave, emission_date, value, nsu, file_type, situacao, municipio_emitente, emitente_cnpj, emitente_nome, destinatario_cnpj_cpf, destinatario_nome, tipo_nf"
    ).eq("report_id", report_id).execute()
    report["files"] = files_r.data or []
    return report
