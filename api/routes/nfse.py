"""NFSe API routes: download, jobs, configs, reports."""
import calendar
import threading
import uuid
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from api.core.auth import check_config_org, check_report_org, get_current_user_id
from api.core.nfse_runner import run_nfse_download
from api.config import USE_JOBS_TABLE

router = APIRouter()

# In-memory job store when USE_JOBS_TABLE is false
_jobs: dict[str, dict] = {}
_jobs_lock = threading.Lock()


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
        with _jobs_lock:
            _jobs[job_id] = dict(data)


def _job_update(job_id: str, updates: dict) -> None:
    if USE_JOBS_TABLE:
        supabase = _get_supabase()
        supabase.table("nfse_jobs").update(updates).eq("job_id", job_id).execute()
    else:
        with _jobs_lock:
            if job_id in _jobs:
                _jobs[job_id].update(updates)


def _job_get(job_id: str) -> dict | None:
    if USE_JOBS_TABLE:
        supabase = _get_supabase()
        r = supabase.table("nfse_jobs").select("*").eq("job_id", job_id).limit(1).execute()
        if not r.data or len(r.data) == 0:
            return None
        row = r.data[0]
        return {
            "config_id": row["config_id"],
            "status": row["status"],
            "report_id": row.get("report_id"),
            "total_files": row.get("total_files"),
            "error_message": row.get("error_message"),
            "started_at": row.get("started_at"),
            "finished_at": row.get("finished_at"),
        }
    with _jobs_lock:
        return _jobs.get(job_id)


def _job_has_running_for_config(config_id: str) -> bool:
    if USE_JOBS_TABLE:
        supabase = _get_supabase()
        r = supabase.table("nfse_jobs").select("job_id").eq("config_id", config_id).eq("status", "running").limit(1).execute()
        return bool(r.data and len(r.data) > 0)
    with _jobs_lock:
        for j in _jobs.values():
            if j.get("config_id") == config_id and j.get("status") == "running":
                return True
    return False


class DownloadBody(BaseModel):
    config_id: str


@router.post("/download", status_code=status.HTTP_202_ACCEPTED)
def start_download(
    body: DownloadBody,
    user_id: Annotated[str, Depends(get_current_user_id)],
):
    """
    POST /api/nfse/download
    Body: { "config_id": "uuid" }
    Returns 202 { "job_id": "uuid", "status": "pending" }
    """
    config_id = body.config_id
    if not config_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="config_id required")
    check_config_org(user_id, config_id)

    if _job_has_running_for_config(config_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A download is already running for this config",
        )
    job_id = str(uuid.uuid4())
    job_data = {
        "config_id": config_id,
        "status": "pending",
        "report_id": None,
        "total_files": None,
        "error_message": None,
        "started_at": None,
        "finished_at": None,
    }
    _job_create(job_id, job_data)

    def run():
        from datetime import datetime, timezone
        supabase = _get_supabase()
        _job_update(job_id, {"status": "running", "started_at": datetime.now(timezone.utc).isoformat()})
        logs: list[str] = []

        def write(msg: str):
            logs.append(msg)

        result = run_nfse_download(supabase, config_id, write_callback=write)
        _job_update(job_id, {
            "status": "success" if result["status"] == "success" else "error",
            "report_id": result.get("report_id"),
            "total_files": result.get("total_files", 0),
            "error_message": result.get("error_message"),
            "finished_at": result.get("finished_at"),
        })

    t = threading.Thread(target=run)
    t.start()
    return {"job_id": job_id, "status": "pending"}


@router.get("/jobs/{job_id}")
def get_job(
    job_id: str,
    user_id: Annotated[str, Depends(get_current_user_id)],
):
    """
    GET /api/nfse/jobs/{job_id}
    Returns status, report_id?, total_files?, error_message?, started_at, finished_at.
    """
    job = _job_get(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    check_config_org(user_id, job["config_id"])
    return {
        "status": job["status"],
        "report_id": job.get("report_id"),
        "total_files": job.get("total_files"),
        "error_message": job.get("error_message"),
        "started_at": job.get("started_at"),
        "finished_at": job.get("finished_at"),
    }


# --- Listagens (configs, reports) ---

@router.get("/configs")
def list_configs(
    user_id: Annotated[str, Depends(get_current_user_id)],
    org_id: str | None = None,
):
    """GET /api/nfse/configs - listar configs NFS-e da org do usuário (opcional: org_id para multi-org)."""
    if user_id == "__api_key__":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="JWT required for configs")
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
        .select("id, company_id, last_nsu, delay_seconds, timeout, is_active, companies(name, cnpj)")
        .eq("dfe_type", "nfse")
        .eq("is_active", True)
        .in_("company_id", company_ids)
        .execute()
    )
    return r.data or []


# Checklist estático dos dados necessários para o teste de upload BOX-e (API Domínio)
BOXE_TEST_REQUIRED_DATA = [
    {"key": "client_id", "description": "Client ID OAuth", "where": "Domínio/Thomson (api.dominio@tr.com)"},
    {"key": "client_secret", "description": "Client Secret OAuth", "where": "Domínio/Thomson (api.dominio@tr.com)"},
    {"key": "x_integration_key_or_integration_key", "description": "Chave do contador (x-integration-key) ou integrationKey já gerada", "where": "Escritório de contabilidade do cliente"},
    {"key": "boxe_ativo", "description": "Confirmação de que o módulo BOX-e está ativo para o cliente", "where": "Escritório Domínio / contrato"},
]


@router.get("/boxe-test-setup")
def get_boxe_test_setup(
    config_id: str,
    user_id: Annotated[str, Depends(get_current_user_id)],
):
    """
    GET /api/nfse/boxe-test-setup?config_id={uuid}
    Retorna os dados necessários para o teste de upload NFS-e para BOX-e (API Domínio)
    e a lista de arquivos XML da configuração selecionada para escolha do arquivo do teste.
    """
    if user_id == "__api_key__":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="JWT required for boxe-test-setup")
    check_config_org(user_id, config_id)
    supabase = _get_supabase()
    r = (
        supabase.table("company_dfe_config")
        .select("id, company_id, companies(id, cnpj, name, org_id)")
        .eq("id", config_id)
        .eq("dfe_type", "nfse")
        .eq("is_active", True)
        .limit(1)
        .execute()
    )
    if not r.data or len(r.data) == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config not found or not NFSe or inactive")
    row = r.data[0]
    company_id = row.get("company_id")
    companies = row.get("companies")
    if isinstance(companies, dict):
        config_payload = {
            "config_id": row["id"],
            "company_id": company_id,
            "company_name": companies.get("name"),
            "company_cnpj": companies.get("cnpj"),
            "org_id": companies.get("org_id"),
        }
    else:
        config_payload = {"config_id": row["id"], "company_id": company_id, "company_name": None, "company_cnpj": None, "org_id": None}

    reports_r = (
        supabase.table("nfse_download_reports")
        .select("id")
        .eq("company_id", company_id)
        .order("started_at", desc=True)
        .limit(500)
        .execute()
    )
    report_ids = [x["id"] for x in (reports_r.data or [])]
    if not report_ids:
        return {
            "config": config_payload,
            "required_data": BOXE_TEST_REQUIRED_DATA,
            "files": [],
        }
    file_columns = "id, report_id, storage_path, nfse_number, emission_date, value, nsu, file_type, situacao, municipio_emissor, tomador_cnpj_cpf, tomador_nome, tipo_nfse"
    files_r = (
        supabase.table("nfse_download_files")
        .select(file_columns)
        .in_("report_id", report_ids)
        .eq("file_type", "xml")
        .order("emission_date", desc=True)
        .limit(1000)
        .execute()
    )
    files_list = files_r.data or []
    return {
        "config": config_payload,
        "required_data": BOXE_TEST_REQUIRED_DATA,
        "files": files_list,
    }


class BoxeValidateTokenBody(BaseModel):
    client_id: str
    client_secret: str


class BoxeValidateKeyBody(BaseModel):
    client_id: str
    client_secret: str
    x_integration_key: str


class BoxeTestUploadBody(BaseModel):
    config_id: str
    storage_path: str
    check_status: bool = True
    boxe: bool = True
    client_id: str | None = None
    client_secret: str | None = None
    integration_key: str | None = None
    x_integration_key: str | None = None


@router.post("/boxe-test-validate-token")
def boxe_test_validate_token(
    body: BoxeValidateTokenBody,
    user_id: Annotated[str, Depends(get_current_user_id)],
):
    """Valida Client ID e Client Secret (obtém token OAuth)."""
    if user_id == "__api_key__":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="JWT required")
    try:
        from api.core.dominio_boxe import validate_token
        return validate_token(body.client_id, body.client_secret)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/boxe-test-validate-key")
def boxe_test_validate_key(
    body: BoxeValidateKeyBody,
    user_id: Annotated[str, Depends(get_current_user_id)],
):
    """Valida chave do contador (activation/info)."""
    if user_id == "__api_key__":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="JWT required")
    try:
        from api.core.dominio_boxe import validate_activation_key
        return validate_activation_key(
            body.client_id, body.client_secret, body.x_integration_key
        )
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/boxe-test-upload")
def run_boxe_test_upload(
    body: BoxeTestUploadBody,
    user_id: Annotated[str, Depends(get_current_user_id)],
):
    """
    POST /api/nfse/boxe-test-upload
    Body: config_id, storage_path, check_status, boxe e opcionalmente
    client_id, client_secret, integration_key ou x_integration_key.
    Se credenciais não forem enviadas, usa variáveis de ambiente.
    """
    if user_id == "__api_key__":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="JWT required for boxe-test-upload")
    check_config_org(user_id, body.config_id)
    supabase = _get_supabase()
    r = (
        supabase.table("company_dfe_config")
        .select("company_id")
        .eq("id", body.config_id)
        .eq("dfe_type", "nfse")
        .limit(1)
        .execute()
    )
    if not r.data or len(r.data) == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config not found")
    company_id = r.data[0]["company_id"]
    reports_r = (
        supabase.table("nfse_download_reports")
        .select("id")
        .eq("company_id", company_id)
        .execute()
    )
    report_ids = [x["id"] for x in (reports_r.data or [])]
    if not report_ids:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Nenhum relatório para esta configuração")
    file_check = (
        supabase.table("nfse_download_files")
        .select("id")
        .in_("report_id", report_ids)
        .eq("storage_path", body.storage_path)
        .eq("file_type", "xml")
        .limit(1)
        .execute()
    )
    if not file_check.data or len(file_check.data) == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Arquivo não encontrado ou não pertence a esta configuração",
        )
    credentials = None
    if body.client_id or body.client_secret or body.integration_key or body.x_integration_key:
        credentials = {
            "client_id": body.client_id or "",
            "client_secret": body.client_secret or "",
            "integration_key": body.integration_key or "",
            "x_integration_key": body.x_integration_key or "",
        }
    try:
        from api.core.dominio_boxe import run_upload_from_storage
        result = run_upload_from_storage(
            supabase,
            body.storage_path,
            boxe=body.boxe,
            check_status=body.check_status,
            credentials=credentials,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))


def _apply_file_filters(q, data_inicial: str | None, data_final: str | None, valor_min: float | None, valor_max: float | None, situacao: str | None, municipio: str | None, tipo_nfse: str | None, pessoa: str | None):
    """Apply file-level filters to a nfse_download_files query. Pessoa filter applied in Python."""
    if data_inicial:
        q = q.gte("emission_date", data_inicial)
    if data_final:
        q = q.lte("emission_date", data_final)
    if valor_min is not None:
        q = q.gte("value", valor_min)
    if valor_max is not None:
        q = q.lte("value", valor_max)
    if situacao:
        q = q.eq("situacao", situacao)
    if municipio:
        q = q.ilike("municipio_emissor", f"%{municipio}%")
    if tipo_nfse and tipo_nfse in ("emitida", "tomada"):
        q = q.eq("tipo_nfse", tipo_nfse)
    return q


def _filter_files_pessoa(files: list, pessoa: str) -> list:
    """Filter files by pessoa (ilike on tomador_nome or tomador_cnpj_cpf)."""
    if not pessoa or not pessoa.strip():
        return files
    p = pessoa.strip().lower()
    return [f for f in files if (f.get("tomador_nome") or "").lower().find(p) >= 0 or (f.get("tomador_cnpj_cpf") or "").replace(".", "").replace("/", "").replace("-", "").find(p.replace(".", "").replace("/", "").replace("-", "")) >= 0]


def _last_day_of_month(yyyy_mm: str) -> str:
    """Return last day of month as YYYY-MM-DD. yyyy_mm must be 'YYYY-MM'."""
    if not yyyy_mm or len(yyyy_mm) < 7:
        return ""
    try:
        year, month = int(yyyy_mm[:4]), int(yyyy_mm[5:7])
        if 1 <= month <= 12:
            last = calendar.monthrange(year, month)[1]
            return f"{year}-{month:02d}-{last}"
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
    valor_min: float | None = None,
    valor_max: float | None = None,
    situacao: str | None = None,
    municipio: str | None = None,
    tipo_nfse: str | None = None,
    pessoa: str | None = None,
    limit: int = 50,
    offset: int = 0,
):
    """GET /api/nfse/reports - listar relatórios com filtros e resumo (total arquivos, total valor). tipo_nfse: 'emitida' | 'tomada'."""
    if user_id == "__api_key__":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="JWT required for reports")
    from api.core.auth import get_user_org_ids
    org_ids = get_user_org_ids(user_id)
    if not org_ids:
        return {"reports": [], "summary": {"total_files": 0, "total_value": 0.0}}
    supabase = _get_supabase()
    q = (
        supabase.table("nfse_download_reports")
        .select("id, company_id, org_id, started_at, finished_at, status, period_start, period_end, total_files, total_value, error_message, companies(name)")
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
        data_inicial = data_inicial or (f"{competencia}-01" if len(competencia) >= 7 else None)
        data_final = data_final or _last_day_of_month(competencia)
    has_file_filters = any([data_inicial, data_final, valor_min is not None, valor_max is not None, situacao, municipio, tipo_nfse, pessoa])
    file_columns_full = "id, report_id, storage_path, nfse_number, emission_date, value, nsu, file_type, situacao, municipio_emissor, tomador_cnpj_cpf, tomador_nome, tipo_nfse"
    file_columns_base = "id, report_id, storage_path, nfse_number, emission_date, value, nsu, file_type"

    if has_file_filters and report_ids:
        file_filter_ok = False
        try:
            qf = supabase.table("nfse_download_files").select(file_columns_full).in_("report_id", report_ids)
            qf = _apply_file_filters(qf, data_inicial, data_final, valor_min, valor_max, situacao, municipio, tipo_nfse, None)
            files_r = qf.execute()
            files_list = _filter_files_pessoa(files_r.data or [], pessoa or "")
            by_report: dict = {}
            total_files = 0
            total_value = 0.0
            for f in files_list:
                rid = f["report_id"]
                by_report.setdefault(rid, []).append(f)
                total_files += 1
                total_value += float(f.get("value") or 0)
            report_ids_with_files = list(by_report.keys())
            reports_all = [x for x in reports_all if x["id"] in report_ids_with_files]
            for rep in reports_all:
                flist = by_report.get(rep["id"], [])
                rep["files"] = flist
                rep["total_files"] = len(flist)
                rep["total_value"] = round(sum(float(f.get("value") or 0) for f in flist), 2)
            summary = {"total_files": total_files, "total_value": round(total_value, 2)}
            file_filter_ok = True
        except Exception:
            pass
        if not file_filter_ok:
            try:
                qf = supabase.table("nfse_download_files").select(file_columns_base if not tipo_nfse else file_columns_full).in_("report_id", report_ids)
                qf = _apply_file_filters(qf, data_inicial, data_final, valor_min, valor_max, None, None, tipo_nfse, None)
                files_r = qf.execute()
                files_list = files_r.data or []
                by_report = {}
                total_files = 0
                total_value = 0.0
                for f in files_list:
                    rid = f["report_id"]
                    by_report.setdefault(rid, []).append(f)
                    total_files += 1
                    total_value += float(f.get("value") or 0)
                report_ids_with_files = list(by_report.keys())
                reports_all = [x for x in reports_all if x["id"] in report_ids_with_files]
                for rep in reports_all:
                    flist = by_report.get(rep["id"], [])
                    rep["files"] = flist
                    rep["total_files"] = len(flist)
                    rep["total_value"] = round(sum(float(f.get("value") or 0) for f in flist), 2)
                summary = {"total_files": total_files, "total_value": round(total_value, 2)}
            except Exception:
                total_files = sum(int(x.get("total_files") or 0) for x in reports_all)
                total_value = sum(float(x.get("total_value") or 0) for x in reports_all)
                summary = {"total_files": total_files, "total_value": round(total_value, 2)}
                for rep in reports_all:
                    rep["files"] = []
    else:
        total_files = sum(int(x.get("total_files") or 0) for x in reports_all)
        total_value = sum(float(x.get("total_value") or 0) for x in reports_all)
        summary = {"total_files": total_files, "total_value": round(total_value, 2)}
        for rep in reports_all:
            rep["files"] = []

    reports_all = reports_all[offset : offset + limit]
    return {"reports": reports_all, "summary": summary}


@router.get("/reports/{report_id}")
def get_report(
    report_id: str,
    user_id: Annotated[str, Depends(get_current_user_id)],
):
    """GET /api/nfse/reports/{report_id} - detalhes do relatório e lista de arquivos."""
    check_report_org(user_id, report_id)
    supabase = _get_supabase()
    r = (
        supabase.table("nfse_download_reports")
        .select("*, companies(name)")
        .eq("id", report_id)
        .limit(1)
        .execute()
    )
    if not r.data or len(r.data) == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    report = r.data[0]
    files_r = (
        supabase.table("nfse_download_files")
        .select("id, storage_path, nfse_number, emission_date, value, nsu, file_type, situacao, municipio_emissor, tomador_cnpj_cpf, tomador_nome, tipo_nfse")
        .eq("report_id", report_id)
        .execute()
    )
    report["files"] = files_r.data or []
    return report
