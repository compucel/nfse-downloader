"""
Núcleo de download NFS-e: busca config, certificado, executa download e grava relatório.
Interface conforme PRD 15.3. A lógica real do Portal Nacional pode ser integrada
(código do DocDelivery scripts/nfse-python) substituindo _run_downloader_stub.
"""
import json
import re
from datetime import datetime, timezone
from typing import Callable

from supabase import Client

from api.config import DFE_CERT_PASS_PLAIN

BUCKET = "document-delivery"


def _normalize_cnpj_cpf(value: str) -> str:
    """Retorna apenas dígitos para comparação."""
    if not value:
        return ""
    return re.sub(r"\D", "", value)


def _classify_tipo_nfse(company_cnpj: str, prestador_cnpj: str, tomador_cnpj: str) -> str | None:
    """Classifica como 'emitida' (empresa = prestador), 'tomada' (empresa = tomador) ou None."""
    company = _normalize_cnpj_cpf(company_cnpj)
    prestador = _normalize_cnpj_cpf(prestador_cnpj) if prestador_cnpj else ""
    tomador = _normalize_cnpj_cpf(tomador_cnpj) if tomador_cnpj else ""
    if not company:
        return None
    if prestador and company == prestador:
        return "emitida"
    if tomador and company == tomador:
        return "tomada"
    return None


def _get_supabase() -> Client:
    from supabase import create_client
    from api.config import SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)


def _load_config(supabase: Client, config_id: str) -> dict:
    """Buscar company_dfe_config com join em companies."""
    r = (
        supabase.table("company_dfe_config")
        .select("*, companies(id, cnpj, name, org_id)")
        .eq("id", config_id)
        .eq("dfe_type", "nfse")
        .limit(1)
        .execute()
    )
    if not r.data or len(r.data) == 0:
        raise ValueError(f"Config {config_id} not found or not NFSe")
    return r.data[0]


def _download_cert(supabase: Client, cert_storage_path: str) -> bytes:
    """Baixar certificado do bucket document-delivery."""
    r = supabase.storage.from_(BUCKET).download(cert_storage_path)
    return r


def _resolve_cert_password(config_row: dict, company_id: str) -> str:
    """Senha: DFE_CERT_PASS_PLAIN (env) por company_id ou cert_pass_encrypted na config."""
    if DFE_CERT_PASS_PLAIN:
        try:
            data = json.loads(DFE_CERT_PASS_PLAIN)
            pwd = data.get(company_id)
            if pwd is not None:
                return pwd
        except json.JSONDecodeError:
            pass
    enc = config_row.get("cert_pass_encrypted")
    if enc:
        # TODO: decrypt if stored encrypted; for now assume plain in DB for dev
        return enc
    raise ValueError("Certificate password not found (set DFE_CERT_PASS_PLAIN or cert_pass_encrypted)")


def _compute_period(uploaded: list[dict], started_at: datetime) -> tuple[str, str]:
    """Retorna (period_start, period_end) a partir de emission_date dos itens ou da data de início."""
    default = started_at.strftime("%Y-%m-%d")
    dates = [f.get("emission_date") for f in uploaded if f.get("emission_date")]
    if not dates:
        return default, default
    dates.sort()
    return dates[0], dates[-1]


def _create_report(
    supabase: Client,
    company_id: str,
    org_id: str,
    status: str,
    uploaded: list[dict],
    error_message: str | None,
    period_start: str | None,
    period_end: str | None,
    started_at: datetime,
    finished_at: datetime,
) -> str:
    """Criar registro em nfse_download_reports e nfse_download_files; retorna report_id."""
    if period_start is None or period_end is None:
        period_start, period_end = _compute_period(uploaded, started_at)
    total_value = sum((f.get("value") or 0) for f in uploaded)
    report = {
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
    r = supabase.table("nfse_download_reports").insert(report).execute()
    if not r.data or len(r.data) == 0:
        raise RuntimeError("Failed to insert report")
    report_id = r.data[0]["id"]

    for f in uploaded:
        row = {
            "report_id": report_id,
            "company_id": company_id,
            "file_type": f.get("file_type", "xml"),
            "storage_path": f.get("storage_path", ""),
            "nfse_number": f.get("nfse_number"),
            "emission_date": f.get("emission_date"),
            "value": f.get("value"),
            "nsu": f.get("nsu"),
            "situacao": f.get("situacao"),
            "municipio_emissor": f.get("municipio_emissor"),
            "tomador_cnpj_cpf": f.get("tomador_cnpj_cpf"),
            "tomador_nome": f.get("tomador_nome"),
            "tipo_nfse": f.get("tipo_nfse"),
        }
        supabase.table("nfse_download_files").insert(row).execute()

    return report_id


def _update_last_nsu(supabase: Client, config_id: str, last_nsu: str) -> None:
    """Atualizar last_nsu na company_dfe_config."""
    supabase.table("company_dfe_config").update({"last_nsu": last_nsu}).eq("id", config_id).execute()


def _run_downloader_real(
    pfx_bytes: bytes,
    pfx_password: str,
    cnpj: str,
    config_id: str,
    get_last_nsu: Callable[[], str],
    save_last_nsu: Callable[[str], None],
    on_file: Callable[[dict], None],
    delay_seconds: int,
    timeout: int,
    download_pdf: bool,
    write: Callable[[str], None],
    running: Callable[[], bool],
    supabase: Client,
    org_id: str,
    company_id: str,
    uploaded: list[dict],
) -> list[dict]:
    """
    Run real Portal Nacional downloader; upload each XML to bucket, parse, append to uploaded.
    """
    from api.core.nfse import NFSeDownloader, Config, upload_nfse_file, parse_nfse_xml

    def get_last_nsu_int() -> int:
        return int(get_last_nsu() or "0")

    def save_last_nsu_int(n: int) -> None:
        save_last_nsu(str(n))

    def write2(msg: str, log: bool = True) -> None:
        write(msg)

    def on_file_downloader(
        xml_bytes: bytes,
        chave: str,
        nsu_item: int,
        ano: str,
        mes: str,
        filename: str,
    ) -> None:
        emission_date = f"{ano}-{mes}-01" if ano and mes else ""
        try:
            path = upload_nfse_file(
                supabase, org_id, company_id, xml_bytes, filename, emission_date, "xml"
            )
        except Exception as e:
            write(f"Erro ao enviar {filename}: {e}")
            return
        parsed = parse_nfse_xml(xml_bytes)
        parsed["nsu"] = nsu_item
        tipo_nfse = _classify_tipo_nfse(
            cnpj,
            parsed.get("prestador_cnpj_cpf") or "",
            parsed.get("tomador_cnpj_cpf") or "",
        )
        item = {
            "file_type": "xml",
            "storage_path": path,
            "nfse_number": parsed.get("numero") or chave,
            "emission_date": parsed.get("dataEmissao") or emission_date,
            "value": parsed.get("valor", 0) or 0,
            "nsu": nsu_item,
            "situacao": parsed.get("situacao") or None,
            "municipio_emissor": parsed.get("municipio_emissor") or None,
            "tomador_cnpj_cpf": parsed.get("tomador_cnpj_cpf") or None,
            "tomador_nome": parsed.get("tomador_nome") or None,
            "tipo_nfse": tipo_nfse,
        }
        uploaded.append(item)
        on_file(item)

    cfg = Config(
        cert_path="",
        cert_pass=pfx_password,
        cnpj=cnpj,
        delay_seconds=delay_seconds,
        timeout=timeout,
        download_pdf=download_pdf,
    )
    downloader = NFSeDownloader(cfg)
    try:
        downloader.run_supabase(
            pfx_bytes,
            pfx_password,
            cnpj,
            get_last_nsu_int,
            save_last_nsu_int,
            on_file_downloader,
            delay_seconds=delay_seconds,
            timeout=timeout,
            download_pdf=download_pdf,
            write=write2,
            running=running,
        )
    finally:
        downloader.close()
    return uploaded


def run_nfse_download(
    supabase: Client,
    config_id: str,
    write_callback: Callable[[str], None] | None = None,
    running_callback: Callable[[], bool] | None = None,
) -> dict:
    """
    Executa o fluxo de download NFS-e para a config_id.
    Retorna: report_id, total_files, status ("success"|"error"), error_message?, started_at, finished_at.
    """
    started_at = datetime.now(timezone.utc)
    write = write_callback or (lambda _: None)
    running = running_callback or (lambda: True)

    try:
        config_row = _load_config(supabase, config_id)
        company = config_row.get("companies") or {}
        company_id = config_row.get("company_id")
        org_id = company.get("org_id")
        cnpj = company.get("cnpj", "")
        cert_storage_path = config_row.get("cert_storage_path")
        if not cert_storage_path or not company_id or not org_id:
            raise ValueError("Config missing cert_storage_path, company_id or org_id")

        pfx_bytes = _download_cert(supabase, cert_storage_path)
        pfx_password = _resolve_cert_password(config_row, company_id)

        def get_last_nsu() -> str:
            return config_row.get("last_nsu") or "0"

        def save_last_nsu(nsu: str) -> None:
            _update_last_nsu(supabase, config_id, nsu)

        uploaded: list[dict] = []

        def on_file(f: dict) -> None:
            uploaded.append(f)

        delay_seconds = int(config_row.get("delay_seconds") or 1)
        timeout = int(config_row.get("timeout") or 300)
        download_pdf = bool(config_row.get("download_pdf"))

        _run_downloader_real(
            pfx_bytes,
            pfx_password,
            cnpj,
            config_id,
            get_last_nsu,
            save_last_nsu,
            on_file,
            delay_seconds,
            timeout,
            download_pdf,
            write,
            running,
            supabase,
            org_id,
            company_id,
            uploaded,
        )

        finished_at = datetime.now(timezone.utc)
        report_id = _create_report(
            supabase,
            company_id,
            org_id,
            "sucesso",
            uploaded,
            None,
            None,
            None,
            started_at,
            finished_at,
        )
        return {
            "report_id": report_id,
            "total_files": len(uploaded),
            "status": "success",
            "error_message": None,
            "started_at": started_at.isoformat(),
            "finished_at": finished_at.isoformat(),
        }
    except Exception as e:
        finished_at = datetime.now(timezone.utc)
        error_message = str(e)
        write(f"Erro: {error_message}")
        report_id = None
        try:
            config_row = _load_config(supabase, config_id)
            company = config_row.get("companies") or {}
            company_id = config_row.get("company_id")
            org_id = company.get("org_id")
        except Exception:
            company_id = org_id = None
        if company_id and org_id:
            try:
                report_id = _create_report(
                    supabase,
                    company_id,
                    org_id,
                    "erro",
                    [],
                    error_message,
                    None,
                    None,
                    started_at,
                    finished_at,
                )
            except Exception:
                pass
        return {
            "report_id": report_id,
            "total_files": 0,
            "status": "error",
            "error_message": error_message,
            "started_at": started_at.isoformat(),
            "finished_at": finished_at.isoformat(),
        }
