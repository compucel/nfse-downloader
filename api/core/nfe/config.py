"""Configuração do downloader NF-e / NFC-e."""
from dataclasses import dataclass, field


@dataclass
class NFEConfig:
    """Configuração para download via SEFAZ-RS (NF-e mod 55, NFC-e mod 65)."""

    cert_path: str = ""
    cert_pass: str = ""
    cnpj: str = ""
    mod: str = "55"          # "55" = NF-e, "65" = NFC-e
    ind_emit: int = 7        # 0=nenhum 1=NF-e+cancel 2=CCe 4=manifest 7=todos
    ind_dest: int = 7        # mesmos valores
    delay_seconds: int = 900  # mínimo 15 min entre lotes quando < 50 docs
    timeout: int = 60
    tp_amb: str = "1"        # "1" = produção, "2" = homologação
    ver_aplic: str = "1.0"
