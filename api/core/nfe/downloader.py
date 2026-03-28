"""
NFEDownloader — download NF-e / NFC-e via NFeDistribuicaoDFe (SEFAZ Nacional).

Serviço: https://www1.nfe.fazenda.gov.br/NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx
Método:  nfeDistDFeInteresse  (SOAP 1.2 + mTLS)
Mesmo serviço que o ACBr usa em DistribuicaoDFePorUltNSU.

Fluxo:
  1. Monta distDFeInt com ultNSU
  2. POST SOAP mTLS → retDistDFeInt
  3. loteDistDFeInt → lista de <docZip NSU="..." schema="...">base64(gzip(XML))</docZip>
  4. Para cada docZip: descomprime → chama on_file()
  5. cStat 137 = sem docs; 138 = docs encontrados
  6. Lote < 50 → aguarda delay_seconds
"""
import base64
import gzip
import logging
import time
import xml.etree.ElementTree as ET
from typing import Callable, Optional

import requests

from api.core.cert_utils import pfx_to_pem
from .config import NFEConfig

logger = logging.getLogger(__name__)

_ENDPOINT_PROD = "https://www1.nfe.fazenda.gov.br/NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx"
_ENDPOINT_HML  = "https://hom.nfe.fazenda.gov.br/NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx"
_SOAP_ACTION   = "http://www.portalfiscal.inf.br/nfe/wsdl/NFeDistribuicaoDFe/nfeDistDFeInteresse"

_MAX_LOTE = 50


def _nsu_fmt(nsu: int) -> str:
    return str(nsu).zfill(15)


def _build_soap_envelope(cnpj: str, c_uf_autor: int, last_nsu: int,
                          tp_amb: str, versao: str = "1.01") -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope"
            xmlns:n="http://www.portalfiscal.inf.br/nfe/wsdl/NFeDistribuicaoDFe">
  <s:Body>
    <n:nfeDistDFeInteresse>
      <n:nfeDadosMsg>
        <distDFeInt versao="{versao}" xmlns="http://www.portalfiscal.inf.br/nfe">
          <tpAmb>{tp_amb}</tpAmb>
          <cUFAutor>{c_uf_autor}</cUFAutor>
          <CNPJ>{cnpj}</CNPJ>
          <distNSU>
            <ultNSU>{_nsu_fmt(last_nsu)}</ultNSU>
          </distNSU>
        </distDFeInt>
      </n:nfeDadosMsg>
    </n:nfeDistDFeInteresse>
  </s:Body>
</s:Envelope>"""


def _parse_response(soap_xml: bytes) -> tuple[str, str, int | None, list[dict]]:
    """
    Parse retDistDFeInt do envelope SOAP.
    Retorna: (cStat, xMotivo, ultNSU, list_of_docs)
    Cada doc: {"nsu": int, "schema": str, "xml_bytes": bytes}
    """
    try:
        root = ET.fromstring(soap_xml)
    except ET.ParseError as e:
        raise RuntimeError(f"Erro ao parsear resposta SOAP: {e}") from e

    ret = None
    for el in root.iter():
        tag = (el.tag or "").split("}")[-1] if "}" in (el.tag or "") else (el.tag or "")
        if tag == "retDistDFeInt":
            ret = el
            break

    if ret is None:
        raise RuntimeError(f"retDistDFeInt não encontrado. Resposta: {soap_xml[:500]}")

    def _txt(parent: ET.Element, local: str) -> str:
        for child in parent:
            t = (child.tag or "").split("}")[-1] if "}" in (child.tag or "") else (child.tag or "")
            if t == local:
                return (child.text or "").strip()
        return ""

    c_stat   = _txt(ret, "cStat")
    x_motivo = _txt(ret, "xMotivo")

    ult_nsu_str = _txt(ret, "ultNSU")
    ult_nsu = int(ult_nsu_str) if ult_nsu_str.isdigit() else None

    docs: list[dict] = []
    for el in ret.iter():
        tag = (el.tag or "").split("}")[-1] if "}" in (el.tag or "") else (el.tag or "")
        if tag != "docZip":
            continue
        nsu_str = el.get("NSU") or el.get("nsu") or "0"
        schema  = el.get("schema") or ""
        b64     = (el.text or "").strip()
        try:
            xml_bytes = gzip.decompress(base64.b64decode(b64))
        except Exception:
            xml_bytes = b64.encode()
        docs.append({
            "nsu": int(nsu_str) if nsu_str.strip().isdigit() else 0,
            "schema": schema,
            "xml_bytes": xml_bytes,
        })

    return c_stat, x_motivo, ult_nsu, docs


def _extrair_chave(xml_bytes: bytes) -> str:
    """Extrai chave de acesso (44 dígitos) do XML."""
    try:
        root = ET.fromstring(xml_bytes)
        for tag in ("chNFe", "chCTe", "Id"):
            for el in root.iter():
                t = (el.tag or "").split("}")[-1] if "}" in (el.tag or "") else (el.tag or "")
                if t == tag:
                    val = (el.text or el.get("Id") or "").strip().lstrip("NFe").lstrip("CTe")
                    if len(val) == 44:
                        return val
        # tenta pegar do atributo Id
        for el in root.iter():
            id_val = el.get("Id") or ""
            digits = "".join(c for c in id_val if c.isdigit())
            if len(digits) == 44:
                return digits
    except Exception:
        pass
    return ""


def _extrair_ano_mes(xml_bytes: bytes) -> tuple[str, str]:
    import datetime
    now = datetime.datetime.now()
    try:
        root = ET.fromstring(xml_bytes)
        for tag in ("dhEmi", "dhEvento", "dEmi", "DataEmissao"):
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


class NFEDownloader:
    """Download NF-e / NFC-e via NFeDistribuicaoDFe (SEFAZ Nacional, SOAP 1.2 + mTLS)."""

    def __init__(self, config: NFEConfig):
        self.config = config

    def run_supabase(
        self,
        pfx_bytes: bytes,
        pfx_password: str,
        cnpj: str,
        mod: str,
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
        c_uf_autor: int = 43,
        on_rate_limit: Callable[[int], None] = lambda _: None,
    ) -> int:
        """
        Executa download via NFeDistribuicaoDFe.
        on_file(xml_bytes, chave, nsu, ano, mes, filename) para cada documento.
        """
        endpoint = _ENDPOINT_PROD if tp_amb == "1" else _ENDPOINT_HML
        nsus_baixados: set[int] = set()
        last_nsu = get_last_nsu()
        nsu_maior_final = last_nsu

        import urllib3
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

        with pfx_to_pem(pfx_bytes=pfx_bytes, pfx_password=pfx_password) as pem_path:
            session = requests.Session()
            session.cert = pem_path
            session.verify = False  # SEFAZ usa ICP-Brasil CA não inclusa no bundle padrão
            try:
                while running():
                    write(f"Consultando ultNSU={_nsu_fmt(last_nsu)} (mod={mod}, CNPJ={cnpj})...")
                    envelope = _build_soap_envelope(cnpj, c_uf_autor, last_nsu, tp_amb)
                    headers = {
                        "Content-Type": "application/soap+xml; charset=utf-8",
                        "SOAPAction": _SOAP_ACTION,
                    }
                    try:
                        resp = session.post(endpoint, data=envelope.encode("utf-8"),
                                            headers=headers, timeout=timeout)
                    except requests.exceptions.RequestException as e:
                        write(f"Erro de conexão: {e}")
                        save_last_nsu(last_nsu)
                        break

                    if resp.status_code not in (200, 500):
                        write(f"Erro HTTP {resp.status_code}: {resp.text[:300]}")
                        save_last_nsu(last_nsu)
                        break

                    try:
                        c_stat, x_motivo, ult_nsu_ret, docs = _parse_response(resp.content)
                    except RuntimeError as e:
                        write(f"Erro ao parsear resposta: {e}")
                        save_last_nsu(last_nsu)
                        break

                    write(f"cStat={c_stat} | {x_motivo} | docs={len(docs)}")

                    if c_stat == "137":
                        write(f"Sem documentos. Aguardando {delay_seconds}s...")
                        save_last_nsu(last_nsu)
                        for _ in range(delay_seconds):
                            if not running():
                                break
                            time.sleep(1)
                        break

                    if c_stat == "656":
                        # Rate limit SEFAZ Nacional — registrar horário e encerrar imediatamente
                        wait = 3600
                        write(f"Rate limit (cStat 656). Próxima tentativa permitida em ~1 hora. Encerrando job.")
                        save_last_nsu(last_nsu)
                        on_rate_limit(wait)
                        return -656  # sinaliza rate limit ao runner

                    if c_stat != "138" or not docs:
                        write(f"Resposta inesperada (cStat={c_stat}). Encerrando.")
                        save_last_nsu(last_nsu)
                        break

                    docs_sorted = sorted(docs, key=lambda d: d["nsu"])
                    stop_loop = False
                    nsu_lote_max = last_nsu

                    for doc in docs_sorted:
                        if not running():
                            stop_loop = True
                            break
                        nsu_item = doc["nsu"]
                        if nsu_item in nsus_baixados:
                            continue
                        nsus_baixados.add(nsu_item)
                        xml_bytes = doc["xml_bytes"]
                        chave = _extrair_chave(xml_bytes)
                        ano, mes = _extrair_ano_mes(xml_bytes)
                        filename = f"NF-e_{ano}-{mes}_{chave or nsu_item}.xml"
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

                    if len(docs) < _MAX_LOTE:
                        write(f"Lote completo ({len(docs)} docs). Aguardando {delay_seconds}s...")
                        for _ in range(delay_seconds):
                            if not running():
                                break
                            time.sleep(1)
                        break
                    else:
                        write(f"Lote cheio ({len(docs)} docs). Buscando próximo lote...")
                        time.sleep(2)  # pausa mínima para evitar rate limit 656

            finally:
                session.close()

        write(f"Processo concluído. Total baixados: {len(nsus_baixados)}")
        return nsu_maior_final
