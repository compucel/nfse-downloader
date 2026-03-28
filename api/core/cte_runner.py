"""
Orquestrador de download CT-e.
Mesmo padrão do nfse_runner.py: busca config → cert → downloader → upload → relatório.
"""
import json
import re
from datetime import datetime, timezone
from typing import Callable

from supabase import Client

from api.config import DFE_CERT_PASS_PLAIN

BUCKET = "document-delivery"


def _normalize_cnpj(value: str) -> str:
    return re.sub(r"\D", "", value or "")


def _get_supabase() -> Client:
    from supabase import create_client
    from api.config import SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)


def _load_config(supabase: Client, config_id: str) -> dict:
    """Busca company_dfe_config (dfe_type=cte) com join em companies."""
    r = (
        supabase.table("company_dfe_config")
        .select("*, companies(id, cnpj, name, org_id)")
        .eq("id", config_id)
        .eq("dfe_type", "cte")
        .limit(1)
        .execute()
    )
    if not r.data or len(r.data) == 0:
        raise ValueError(f"Config {config_id} não encontrada ou não é CT-e")
    return r.data[0]


def _download_cert(supabase: Client, cert_storage_path: str) -> bytes:
    return supabase.storage.from_(BUCKET).download(cert_storage_path)


def _resolve_cert_password(config_row: dict, company_id: str) -> str:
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
        return enc
    raise ValueError("Senha do certificado não encontrada (DFE_CERT_PASS_PLAIN ou cert_pass_encrypted)")


def _classify_tipo_cte(company_cnpj: str, emitente_cnpj: str) -> str:
    """'emitido' se empresa é emitente, 'tomado' caso contrário."""
    company = _normalize_cnpj(company_cnpj)
    emitente = _normalize_cnpj(emitente_cnpj or "")
    if company and emitente and company == emitente:
        return "emitido"
    return "tomado"


def run_cte_download(
    supabase: Client,
    config_id: str,
    write_callback: Callable[[str], None] | None = None,
    running_callback: Callable[[], bool] | None = None,
) -> dict:
    """
    Executa download CT-e para config_id.
    Retorna: report_id, total_files, status, error_message, started_at, finished_at.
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
            raise ValueError("Config incompleta: cert_storage_path, company_id ou org_id ausente")

        pfx_bytes = _download_cert(supabase, cert_storage_path)
        pfx_password = _resolve_cert_password(config_row, company_id)

        ind_emit = int(config_row.get("ind_emit") or 3)
        ind_dest = int(config_row.get("ind_dest") or 3)
        delay_seconds = int(config_row.get("delay_seconds") or 900)
        timeout = int(config_row.get("timeout") or 60)

        last_nsu_state = {"value": int(config_row.get("last_nsu") or 0)}

        def get_last_nsu() -> int:
            return last_nsu_state["value"]

        def save_last_nsu(n: int) -> None:
            last_nsu_state["value"] = n
            supabase.table("company_dfe_config").update({"last_nsu": str(n)}).eq("id", config_id).execute()

        uploaded: list[dict] = []

        from api.core.cte import CTEDownloader, CTEConfig, upload_cte_file, parse_cte_xml

        def on_file(xml_bytes: bytes, chave: str, nsu_item: int, ano: str, mes: str, filename: str) -> None:
            emission_date = f"{ano}-{mes}-01" if ano and mes else ""
            try:
                path = upload_cte_file(supabase, org_id, company_id, xml_bytes, filename, emission_date)
            except Exception as e:
                write(f"Erro ao enviar {filename}: {e}")
                return
            parsed = parse_cte_xml(xml_bytes)
            tipo_cte = _classify_tipo_cte(cnpj, parsed.get("emitente_cnpj") or "")
            if parsed.get("data_emissao"):
                emission_date = parsed["data_emissao"]
            item = {
                "file_type": "xml",
                "storage_path": path,
                "cte_number": parsed.get("numero") or chave,
                "chave": parsed.get("chave") or chave,
                "emission_date": emission_date,
                "value": parsed.get("valor", 0) or 0,
                "nsu": nsu_item,
                "situacao": parsed.get("situacao") or None,
                "emitente_cnpj": parsed.get("emitente_cnpj") or None,
                "emitente_nome": parsed.get("emitente_nome") or None,
                "tomador_cnpj": parsed.get("tomador_cnpj") or None,
                "tomador_nome": parsed.get("tomador_nome") or None,
                "tipo_cte": tipo_cte,
            }
            uploaded.append(item)

        cfg = CTEConfig(cert_pass=pfx_password, cnpj=cnpj)
        downloader = CTEDownloader(cfg)
        downloader.run_supabase(
            pfx_bytes, pfx_password, cnpj, ind_emit, ind_dest,
            get_last_nsu, save_last_nsu, on_file,
            delay_seconds=delay_seconds, timeout=timeout,
            write=write, running=running,
        )

        finished_at = datetime.now(timezone.utc)

        from api.core.cte.reports import create_cte_report
        report_id = create_cte_report(
            supabase, company_id, org_id, "sucesso",
            uploaded, None, started_at, finished_at,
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
            config_row2 = _load_config(supabase, config_id)
            company2 = config_row2.get("companies") or {}
            company_id2 = config_row2.get("company_id")
            org_id2 = company2.get("org_id")
        except Exception:
            company_id2 = org_id2 = None
        if company_id2 and org_id2:
            try:
                from api.core.cte.reports import create_cte_report
                report_id = create_cte_report(
                    supabase, company_id2, org_id2, "erro",
                    [], error_message, started_at, finished_at,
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
