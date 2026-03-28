"""Configuração do downloader CT-e."""
from dataclasses import dataclass


@dataclass
class CTEConfig:
    """Configuração para download CT-e via SEFAZ-RS (mod 57)."""

    cert_path: str = ""
    cert_pass: str = ""
    cnpj: str = ""
    mod: str = "57"
    ind_emit: int = 3   # 0=nenhum 1=CT-e+cancel 2=CCe 3=todos
    ind_dest: int = 3   # ind_toma: mesmos valores
    delay_seconds: int = 900
    timeout: int = 60
    tp_amb: str = "1"
    ver_aplic: str = "1.0"
