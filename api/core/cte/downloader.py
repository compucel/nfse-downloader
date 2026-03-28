"""
CTEDownloader — download CT-e via SEFAZ-RS Contabilista (SOAP 1.2).

Documentação: CTe_BT_RS2015_001_v1.00
Endpoint produção: https://dfe-servico.svrs.rs.gov.br/ws/CTeIntegracao/CTeIntegracao.asmx
Método SOAP: cteIntegracaoContab

Estrutura análoga ao NFEDownloader; diferenças:
  - Request: distCTeRS (indToma ao invés de indDest)
  - Response: retDistCTeRS → loteDistCTeRS → proc[chCTe, schema]
  - mod fixo = 57
"""
import base64
import gzip
import logging
import time
import xml.etree.ElementTree as ET
from typing import Callable

import requests

from api.core.cert_utils import pfx_to_pem
from .config import CTEConfig

logger = logging.getLogger(__name__)

_ENDPOINT_PROD = (
    "https://dfe-servico.svrs.rs.gov.br/ws/CTeIntegracao/CTeIntegracao.asmx"
)
_ENDPOINT_HML = (
    "https://dfe-servico-homologacao.svrs.rs.gov.br/ws/CTeIntegracao/CTeIntegracao.asmx"
)
_SOAP_ACTION = (
    "http://www.portalfiscal.inf.br/cte/wsdl/CTeIntegracao/cteIntegracaoContab"
)
_MAX_LOTE = 50


def _build_soap_envelope(cnpj: str, ind_emit: int, ind_toma: int,
                          last_nsu: int, tp_amb: str, ver_aplic: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope"
            xmlns:c="http://www.portalfiscal.inf.br/cte/wsdl/CTeIntegracao">
  <s:Body>
    <c:cteIntegracaoContab>
      <c:cteDadosMsg>
        <distCTeRS xmlns="http://www.sefaz.rs.gov.br/cte/rs/integracao/v1" versao="1.00">
          <tpAmb>{tp_amb}</tpAmb>
          <verAplic>{ver_aplic}</verAplic>
          <cUF>43</cUF>
          <CNPJ>{cnpj}</CNPJ>
          <mod>57</mod>
          <solRel>
            <indXML>1</indXML>
            <indEmit>{ind_emit}</indEmit>
            <indToma>{ind_toma}</indToma>
            <ultNSU>{last_nsu}</ultNSU>
          </solRel>
        </distCTeRS>
      </c:cteDadosMsg>
    </c:cteIntegracaoContab>
  </s:Body>
</s:Envelope>"""


def _parse_response(soap_xml: bytes) -> tuple[str, str, int | None, list[dict]]:
    """Parse retDistCTeRS. Retorna (cStat, xMotivo, ultNSURet, procs)."""
    try:
        root = ET.fromstring(soap_xml)
    except ET.ParseError as e:
        raise RuntimeError(f"Erro ao parsear resposta SOAP CT-e: {e}") from e

    ret = None
    for el in root.iter():
        tag = (el.tag or "").split("}")[-1] if "}" in (el.tag or "") else (el.tag or "")
        if tag == "retDistCTeRS":
            ret = el
            break

    if ret is None:
        raise RuntimeError("retDistCTeRS não encontrado na resposta")

    def _txt(parent: ET.Element, local: str) -> str:
        for child in parent:
            t = (child.tag or "").split("}")[-1] if "}" in (child.tag or "") else (child.tag or "")
            if t == local:
                return (child.text or "").strip()
        return ""

    c_stat = _txt(ret, "cStat")
    x_motivo = _txt(ret, "xMotivo")
    ult_nsu_str = _txt(ret, "ultNSURet")
    ult_nsu_ret = int(ult_nsu_str) if ult_nsu_str.isdigit() else None

    procs = []
    lote_b64 = _txt(ret, "loteDistComp")
    if lote_b64:
        try:
            lote_gz = base64.b64decode(lote_b64)
            lote_xml = gzip.decompress(lote_gz)
            lote_root = ET.fromstring(lote_xml)
            for proc_el in lote_root:
                ptag = (proc_el.tag or "").split("}")[-1] if "}" in (proc_el.tag or "") else (proc_el.tag or "")
                if ptag != "proc":
                    continue
                nsu_str = proc_el.get("NSU") or proc_el.get("nsu") or "0"
                chave = proc_el.get("chAcesso") or proc_el.get("chave") or ""
                schema = proc_el.get("schema") or ""
                doc_b64 = (proc_el.text or "").strip()
                try:
                    doc_gz = base64.b64decode(doc_b64)
                    doc_xml = gzip.decompress(doc_gz)
                except Exception:
                    doc_xml = ET.tostring(proc_el, encoding="unicode").encode()
                procs.append({
                    "nsu": int(nsu_str) if nsu_str.isdigit() else 0,
                    "chave": chave,
                    "schema": schema,
                    "xml_bytes": doc_xml,
                })
        except Exception as e:
            logger.warning("Erro ao descomprimir loteDistComp CT-e: %s", e)

    return c_stat, x_motivo, ult_nsu_ret, procs


def _extrair_ano_mes(xml_bytes: bytes) -> tuple[str, str]:
    import datetime
    now = datetime.datetime.now()
    try:
        root = ET.fromstring(xml_bytes)
        for tag in ("dhEmi", "dEmi", "dhEvento"):
            for el in root.iter():
                t = (el.tag or "").split("}")[-1] if "}" in (el.tag or "") else (el.tag or "")
                if t == tag and el.text and el.text.strip():
                    txt = el.text.strip()
                    try:
                        dt = datetime.datetime.fromisoformat(txt.replace("Z", ""))
                        return str(dt.year), f"{dt.month:02d}"
                    except Exception:
                        for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
                            try:
                                dt = datetime.datetime.strptime(txt[:10], fmt)
                                return str(dt.year), f"{dt.month:02d}"
                            except Exception:
                                pass
    except Exception:
        pass
    return str(now.year), f"{now.month:02d}"


class CTEDownloader:
    """Download CT-e via SEFAZ-RS Contabilista (SOAP 1.2 + mTLS)."""

    def __init__(self, config: CTEConfig):
        self.config = config

    def run_supabase(
        self,
        pfx_bytes: bytes,
        pfx_password: str,
        cnpj: str,
        ind_emit: int,
        ind_dest: int,
        get_last_nsu: Callable[[], int],
        save_last_nsu: Callable[[int], None],
        on_file: Callable[[bytes, str, int, str, str, str], None],
        delay_seconds: int = 900,
        timeout: int = 60,
        tp_amb: str = "1",
        write: Callable[[str], None] = lambda _: None,
        running: Callable[[], bool] = lambda: True,
    ) -> int:
        """
        Executa o download CT-e em modo Supabase (callbacks).
        Chama on_file(xml_bytes, chave, nsu, ano, mes, filename) para cada documento.
        """
        endpoint = _ENDPOINT_PROD if tp_amb == "1" else _ENDPOINT_HML
        nsus_baixados: set[int] = set()
        last_nsu = get_last_nsu()
        nsu_maior_final = last_nsu

        with pfx_to_pem(pfx_bytes=pfx_bytes, pfx_password=pfx_password) as pem_path:
            session = requests.Session()
            session.cert = pem_path
            session.verify = True
            try:
                while running():
                    write(f"Consultando NSU {last_nsu} CT-e (CNPJ={cnpj})...")
                    envelope = _build_soap_envelope(cnpj, ind_emit, ind_dest, last_nsu, tp_amb, "1.0")
                    headers = {
                        "Content-Type": 'application/soap+xml; charset=utf-8',
                        "SOAPAction": _SOAP_ACTION,
                    }
                    try:
                        resp = session.post(
                            endpoint,
                            data=envelope.encode("utf-8"),
                            headers=headers,
                            timeout=timeout,
                        )
                    except requests.exceptions.RequestException as e:
                        write(f"Erro de conexão: {e}")
                        save_last_nsu(last_nsu)
                        break

                    if resp.status_code not in (200, 500):
                        write(f"Erro HTTP: {resp.status_code} {resp.text[:200]}")
                        save_last_nsu(last_nsu)
                        break

                    try:
                        c_stat, x_motivo, ult_nsu_ret, procs = _parse_response(resp.content)
                    except RuntimeError as e:
                        write(f"Erro ao parsear resposta: {e}")
                        save_last_nsu(last_nsu)
                        break

                    write(f"cStat={c_stat} {x_motivo} | docs={len(procs)}")

                    if c_stat == "117":
                        write(f"Sem documentos CT-e. Aguardando {delay_seconds}s...")
                        save_last_nsu(last_nsu)
                        for _ in range(delay_seconds):
                            if not running():
                                break
                            time.sleep(1)
                        break

                    if c_stat != "118" or not procs:
                        write(f"Resposta inesperada CT-e (cStat={c_stat}). Encerrando.")
                        save_last_nsu(last_nsu)
                        break

                    procs_sorted = sorted(procs, key=lambda p: p["nsu"])
                    stop_loop = False
                    nsu_lote_max = last_nsu
                    for proc in procs_sorted:
                        if not running():
                            stop_loop = True
                            break
                        nsu_item = proc["nsu"]
                        if nsu_item in nsus_baixados:
                            continue
                        nsus_baixados.add(nsu_item)
                        chave = proc["chave"]
                        xml_bytes = proc["xml_bytes"]
                        ano, mes = _extrair_ano_mes(xml_bytes)
                        filename = f"CT-e_{ano}-{mes}_{chave or nsu_item}.xml"
                        write(f"NSU {nsu_item} chave={chave[:10] if chave else '?'}...")
                        on_file(xml_bytes, chave, nsu_item, ano, mes, filename)
                        nsu_lote_max = max(nsu_lote_max, nsu_item)
                        save_last_nsu(nsu_lote_max + 1)

                    nsu_maior_final = nsu_lote_max

                    if stop_loop or not running():
                        save_last_nsu(max(1, nsu_lote_max))
                        break

                    next_nsu = (ult_nsu_ret + 1) if ult_nsu_ret else (nsu_lote_max + 1)
                    last_nsu = next_nsu

                    if len(procs) < _MAX_LOTE:
                        write(f"Lote completo ({len(procs)} docs). Aguardando {delay_seconds}s...")
                        for _ in range(delay_seconds):
                            if not running():
                                break
                            time.sleep(1)
                        break
                    else:
                        write(f"Lote cheio ({len(procs)} docs). Buscando próximo lote...")

            finally:
                session.close()

        write(f"CT-e processo concluído. Total baixados: {len(nsus_baixados)}")
        return nsu_maior_final
