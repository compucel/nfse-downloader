"""
Parse CT-e XML para extrair metadados principais.
Suporta procCTe_v*.xsd (CTe + protCTe) e procEventoCTe.
"""
import re
import xml.etree.ElementTree as ET
from typing import Any


def _tag(el: ET.Element) -> str:
    t = el.tag or ""
    return t.split("}")[-1] if "}" in t else t


def _text(el: ET.Element | None) -> str:
    if el is not None and el.text:
        return el.text.strip()
    return ""


def _find(root: ET.Element, *local_names: str) -> ET.Element | None:
    for el in root.iter():
        if _tag(el) in local_names:
            return el
    return None


def _normalize_digits(value: str) -> str:
    return re.sub(r"\D", "", value or "")


def _normalize_date(txt: str) -> str:
    if not txt:
        return ""
    return txt[:10]


def _extract_cnpj_nome(block: ET.Element) -> tuple[str, str]:
    cnpj = ""
    nome = ""
    for child in block.iter():
        ct = _tag(child)
        if ct in ("CNPJ", "cnpj") and not cnpj:
            cnpj = _normalize_digits(_text(child))
        if ct in ("CPF", "cpf") and not cnpj:
            cnpj = _normalize_digits(_text(child))
        if ct in ("xNome", "xFantasia", "RazaoSocial", "Nome") and not nome:
            nome = _text(child)
    return cnpj, nome


def parse_cte_xml(xml_bytes: bytes) -> dict[str, Any]:
    """
    Extrai metadados de CT-e (procCTe ou CTe puro).
    Retorna dict com:
      numero, chave, data_emissao, valor, situacao,
      emitente_cnpj, emitente_nome, tomador_cnpj, tomador_nome
    """
    result: dict[str, Any] = {
        "numero": "",
        "chave": "",
        "data_emissao": "",
        "valor": 0.0,
        "situacao": "Autorizada",
        "emitente_cnpj": "",
        "emitente_nome": "",
        "tomador_cnpj": "",
        "tomador_nome": "",
    }
    try:
        root = ET.fromstring(xml_bytes)
    except Exception:
        return result

    # Número do CT-e
    el = _find(root, "nCT")
    if el is not None:
        result["numero"] = _text(el)

    # Chave de acesso (44 dígitos)
    for name in ("chCTe", "Id"):
        el = _find(root, name)
        if el is not None:
            val = _normalize_digits(_text(el))
            if len(val) == 44:
                result["chave"] = val
                break

    # Data de emissão
    for name in ("dhEmi", "dEmi"):
        el = _find(root, name)
        if el is not None:
            result["data_emissao"] = _normalize_date(_text(el))
            break

    # Valor total da prestação
    el = _find(root, "vTPrest")
    if el is None:
        el = _find(root, "vRec")
    if el is not None:
        try:
            result["valor"] = float(_text(el).replace(",", ".") or "0")
        except ValueError:
            pass

    # Situação via cStat do protCTe
    el = _find(root, "cStat")
    if el is not None:
        code = _text(el)
        if code in ("101", "135", "136"):
            result["situacao"] = "Cancelada"
        else:
            result["situacao"] = "Autorizada"

    # Emitente
    for block_tag in ("emit", "Emit"):
        for el in root.iter():
            if _tag(el) == block_tag:
                cnpj, nome = _extract_cnpj_nome(el)
                if cnpj:
                    result["emitente_cnpj"] = cnpj
                    result["emitente_nome"] = nome
                break
        if result["emitente_cnpj"]:
            break

    # Tomador (toma, Toma, toma04 — CT-e pode ter toma01..toma04)
    for block_tag in ("toma04", "toma03", "toma", "Toma", "tomador", "Tomador"):
        for el in root.iter():
            if _tag(el) == block_tag:
                cnpj, nome = _extract_cnpj_nome(el)
                if cnpj:
                    result["tomador_cnpj"] = cnpj
                    result["tomador_nome"] = nome
                break
        if result["tomador_cnpj"]:
            break

    return result
