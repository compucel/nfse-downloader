"""
Parse NF-e / NFC-e XML para extrair metadados principais.
Suporta procNFe_v*.xsd (NFe + protNFe) e procEventoNFe (eventos de cancelamento/CCe).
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


def parse_nfe_xml(xml_bytes: bytes) -> dict[str, Any]:
    """
    Extrai metadados de NF-e / NFC-e (procNFe ou NFe puro).
    Retorna dict com:
      numero, chave, data_emissao, valor, situacao,
      municipio_emitente, emitente_cnpj, emitente_nome,
      destinatario_cnpj_cpf, destinatario_nome, tipo_nf
    """
    result: dict[str, Any] = {
        "numero": "",
        "chave": "",
        "data_emissao": "",
        "valor": 0.0,
        "situacao": "Autorizada",
        "municipio_emitente": "",
        "emitente_cnpj": "",
        "emitente_nome": "",
        "destinatario_cnpj_cpf": "",
        "destinatario_nome": "",
        "tipo_nf": "",
    }
    try:
        root = ET.fromstring(xml_bytes)
    except Exception:
        return result

    # Número da nota
    el = _find(root, "nNF")
    if el is not None:
        result["numero"] = _text(el)

    # Chave de acesso (44 dígitos) — pode vir de chNFe ou Id no protNFe
    for name in ("chNFe", "Id"):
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

    # Valor total
    el = _find(root, "vNF")
    if el is not None:
        try:
            result["valor"] = float(_text(el).replace(",", ".") or "0")
        except ValueError:
            pass

    # Situação — via cStat do protNFe
    el = _find(root, "cStat")
    if el is not None:
        code = _text(el)
        # 100 = Autorizada, 101/135/136 = Cancelada
        if code in ("101", "135", "136"):
            result["situacao"] = "Cancelada"
        else:
            result["situacao"] = "Autorizada"

    # Tipo: tpNF 0=entrada, 1=saída
    el = _find(root, "tpNF")
    if el is not None:
        result["tipo_nf"] = "entrada" if _text(el) == "0" else "saida"

    # Emitente
    for block_tag in ("emit", "Emit"):
        for el in root.iter():
            if _tag(el) == block_tag:
                cnpj, nome = _extract_cnpj_nome(el)
                if cnpj:
                    result["emitente_cnpj"] = cnpj
                    result["emitente_nome"] = nome
                    # Município do emitente
                    mun = _find(el, "xMun")
                    if mun is not None:
                        result["municipio_emitente"] = _text(mun)
                break
        if result["emitente_cnpj"]:
            break

    # Destinatário
    for block_tag in ("dest", "Dest"):
        for el in root.iter():
            if _tag(el) == block_tag:
                cnpj, nome = _extract_cnpj_nome(el)
                if cnpj:
                    result["destinatario_cnpj_cpf"] = cnpj
                    result["destinatario_nome"] = nome
                break
        if result["destinatario_cnpj_cpf"]:
            break

    return result
