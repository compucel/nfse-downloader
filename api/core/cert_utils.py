"""
Utilitários de certificado PFX/P12 compartilhados entre downloaders (NFSe, NF-e, CT-e).
"""
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable, Optional

from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
)
from cryptography.hazmat.primitives.serialization.pkcs12 import load_key_and_certificates


@contextmanager
def pfx_to_pem(
    pfx_bytes: Optional[bytes] = None,
    pfx_password: str = "",
    pfx_path: Optional[str] = None,
) -> Iterable[str]:
    """
    Converte PFX (bytes ou path) para arquivo PEM temporário.
    Uso:
        with pfx_to_pem(pfx_bytes=data, pfx_password="senha") as pem_path:
            session.cert = pem_path
    """
    if pfx_bytes is None:
        if pfx_path is None:
            raise ValueError("pfx_bytes ou pfx_path obrigatório")
        pfx_bytes = Path(pfx_path).read_bytes()

    pwd = pfx_password.encode() if pfx_password else b""
    priv_key, cert, add_certs = load_key_and_certificates(pfx_bytes, pwd, None)

    tmp = tempfile.NamedTemporaryFile(suffix=".pem", delete=False)
    pem_path = tmp.name
    tmp.close()

    with open(pem_path, "wb") as f:
        f.write(priv_key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()))
        f.write(cert.public_bytes(Encoding.PEM))
        if add_certs:
            for ca in add_certs:
                f.write(ca.public_bytes(Encoding.PEM))
    try:
        yield pem_path
    finally:
        try:
            os.remove(pem_path)
        except OSError:
            pass
