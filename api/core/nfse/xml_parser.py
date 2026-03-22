"""
Parse NFS-e XML to extract numero, dataEmissao, valor, situacao, municipio, prestador e tomador.
Supports common namespaces (NFSe, ds, etc.) and layouts ABRASF/NFSe Sped.
"""
import re
import xml.etree.ElementTree as ET
from typing import Any


def _normalize_cnpj_cpf(value: str) -> str:
    """Return only digits for comparison."""
    if not value:
        return ""
    return re.sub(r"\D", "", value)


def _text(el: Any) -> str:
    if el is not None and el.text:
        return (el.text or "").strip()
    return ""


def _find_first(root: ET.Element, *local_names: str) -> ET.Element | None:
    for el in root.iter():
        tag = (el.tag or "").split("}")[-1] if "}" in (el.tag or "") else (el.tag or "")
        if tag in local_names:
            return el
    return None


def _normalize_date(txt: str) -> str:
    """Return YYYY-MM-DD from ISO or partial string."""
    if not txt:
        return ""
    if len(txt) >= 10:
        return txt[:10]
    return txt


def _extract_cnpj_nome_from_block(el: ET.Element) -> tuple[str, str]:
    """From a block element (e.g. Prestador or Tomador), extract first CNPJ/CPF and nome. Returns (cnpj_cpf_digits, nome)."""
    cnpj_cpf = ""
    nome = ""
    for child in el.iter():
        ctag = (child.tag or "").split("}")[-1] if "}" in (child.tag or "") else (child.tag or "")
        if ctag in ("CNPJ", "cnpj", "Cnpj") and not cnpj_cpf:
            cnpj_cpf = _normalize_cnpj_cpf(_text(child))
        if ctag in ("CPF", "cpf", "Cpf") and not cnpj_cpf:
            cnpj_cpf = _normalize_cnpj_cpf(_text(child))
        if ctag in ("RazaoSocial", "razaoSocial", "RazaoSocialTomador", "Nome", "nome", "xFantasia", "xnome", "xNome") and not nome:
            nome = _text(child)
    return cnpj_cpf, nome


def parse_nfse_xml(xml_bytes: bytes) -> dict[str, Any]:
    """
    Extract numero, dataEmissao, valor, situacao, municipio_emissor, prestador e tomador.
    Returns dict with: numero, dataEmissao, valor, nsu, situacao, municipio_emissor,
    prestador_cnpj_cpf, prestador_nome, tomador_cnpj_cpf, tomador_nome.
    """
    result: dict[str, Any] = {
        "numero": "",
        "dataEmissao": "",
        "valor": 0.0,
        "nsu": None,
        "situacao": "",
        "municipio_emissor": "",
        "prestador_cnpj_cpf": "",
        "prestador_nome": "",
        "tomador_cnpj_cpf": "",
        "tomador_nome": "",
    }
    try:
        root = ET.fromstring(xml_bytes)
    except Exception:
        return result

    # Numero da nota (incl. layout NFSe Sped: nNFSe, nDFSe)
    for name in ("nNF", "nNFSe", "nDFSe", "Numero", "numero", "NumeroNfse"):
        el = _find_first(root, name)
        if el is not None:
            result["numero"] = _text(el)
            break

    # Data emissão (incl. layout NFSe Sped: dhProc, dhEmi)
    for name in ("dhProc", "dhEmi", "dhEvento", "DataEmissao", "dataEmissao", "DataEmissaoNfse"):
        el = _find_first(root, name)
        if el is not None:
            txt = _text(el)
            if txt:
                result["dataEmissao"] = _normalize_date(txt)
            break

    # Valor (incl. layout NFSe Sped: vLiq, vServ)
    for name in ("vNF", "Valor", "valor", "ValorNfse", "vLiq", "vServ"):
        el = _find_first(root, name)
        if el is not None:
            try:
                result["valor"] = float(_text(el).replace(",", ".") or 0)
            except ValueError:
                pass
            break

    # Situação da nota (Autorizada, Cancelada, etc.) – incl. cStat (NFSe Sped: 100 = autorizada)
    for name in ("cStat", "Situacao", "situacao", "Status", "status", "IndCancelado", "indCancelado", "StatusNfse", "statusNfse"):
        el = _find_first(root, name)
        if el is not None:
            t = _text(el)
            if t:
                if name == "cStat":
                    result["situacao"] = "Cancelada" if t in ("101", "135", "136") else ("Autorizada" if t == "100" else ("Cancelada" if "cancel" in t.lower() else "Autorizada"))
                else:
                    result["situacao"] = "Cancelada" if "cancel" in t.lower() or t == "2" or t == "true" else ("Autorizada" if t else "")
            break
    if not result["situacao"]:
        result["situacao"] = "Autorizada"

    # Município emissor (código IBGE ou nome) – NFSe Sped: xLocEmi, xLocIncid, cLocIncid
    for name in (
        "xLocEmi", "xLocIncid", "NomeMunicipio", "nomeMunicipio", "xMun", "xMunEmissor",
        "Municipio", "municipio", "CodigoMunicipio", "codigoMunicipio", "CodigoMunicipioEmissor", "cLocIncid", "cMun", "cMunEmissor",
    ):
        el = _find_first(root, name)
        if el is not None:
            val = _text(el)
            if val:
                result["municipio_emissor"] = val
                break

    # Prestador: apenas blocos de prestador (emitente do serviço) – Prestador, emit, Emit
    for block in ("Prestador", "prestador", "emit", "Emit"):
        for el in root.iter():
            tag = (el.tag or "").split("}")[-1] if "}" in (el.tag or "") else (el.tag or "")
            if tag != block:
                continue
            cnpj_cpf, nome = _extract_cnpj_nome_from_block(el)
            if cnpj_cpf and not result["prestador_cnpj_cpf"]:
                result["prestador_cnpj_cpf"] = cnpj_cpf
                if nome:
                    result["prestador_nome"] = nome
            if result["prestador_cnpj_cpf"]:
                break
        if result["prestador_cnpj_cpf"]:
            break

    # Tomador: apenas blocos de tomador – toma (NFSe Sped), Tomador, TomadorServico, Destinatario (sem Prestador)
    for block in ("toma", "Tomador", "tomador", "TomadorServico", "tomadorServico", "Destinatario", "destinatario"):
        for el in root.iter():
            tag = (el.tag or "").split("}")[-1] if "}" in (el.tag or "") else (el.tag or "")
            if tag != block:
                continue
            cnpj_cpf, nome = _extract_cnpj_nome_from_block(el)
            if cnpj_cpf and not result["tomador_cnpj_cpf"]:
                result["tomador_cnpj_cpf"] = cnpj_cpf
                if nome:
                    result["tomador_nome"] = nome
            if result["tomador_cnpj_cpf"]:
                break
        if result["tomador_cnpj_cpf"]:
            break

    return result
