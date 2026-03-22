"""
NFSeDownloader - Download NFS-e from Portal Nacional via REST API (adn.nfse.gov.br).
Supports local config (Config) and Supabase mode (callbacks).
"""
import base64
import gzip
import logging
import os
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Iterable, Optional

import requests

from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
)
from cryptography.hazmat.primitives.serialization.pkcs12 import load_key_and_certificates

from .config import Config
from .pdf_downloader import NFSePDFDownloader


class NFSeDownloader:
    """Utility class to download NFS-e documents."""

    BASE_URL = "https://adn.nfse.gov.br/contribuintes/DFe"

    def __init__(self, config: Config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.session: Optional[requests.Session] = None

    def ler_ultimo_nsu(self, cnpj: Optional[str] = None) -> int:
        """Return the last stored NSU for ``cnpj`` (defaults to config)."""
        if cnpj is None:
            cnpj = self.config.cnpj
        fname = f"ultimo_nsu_{cnpj}.txt"
        if os.path.exists(fname):
            with open(fname, "r", encoding="utf-8") as f:
                try:
                    return int(f.read().strip())
                except Exception:
                    pass
        return 1

    def salvar_ultimo_nsu(self, nsu: int, cnpj: Optional[str] = None) -> None:
        """Persist ``nsu`` for ``cnpj`` (defaults to config)."""
        if cnpj is None:
            cnpj = self.config.cnpj
        fname = f"ultimo_nsu_{cnpj}.txt"
        with open(fname, "w", encoding="utf-8") as f:
            f.write(str(nsu))

    @staticmethod
    def extrair_ano_mes(xml_bytes: bytes) -> tuple[str, str]:
        """Return the year and month from ``dhEmi`` or ``dhEvento``."""
        import datetime
        import xml.etree.ElementTree as ET

        now = datetime.datetime.now()
        try:
            root = ET.fromstring(xml_bytes)
            el = None
            for tag in ("dhEmi", "dhEvento", "DataEmissao"):
                for e in root.iter():
                    if (e.tag or "").endswith(tag) and e.text and e.text.strip():
                        el = e
                        break
                if el is not None:
                    break
            if el is not None and el.text:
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
                            continue
        except Exception:
            pass
        return str(now.year), f"{now.month:02d}"

    @contextmanager
    def pfx_to_pem(
        self,
        pfx_path: Optional[str] = None,
        pfx_password: Optional[str] = None,
        pfx_bytes: Optional[bytes] = None,
    ) -> Iterable[str]:
        """Convert PFX (path or bytes) to a temporary PEM file."""
        if pfx_bytes is not None:
            data = pfx_bytes
            pwd = (pfx_password or self.config.cert_pass).encode()
        else:
            pfx_path = pfx_path or self.config.cert_path
            pfx_password = pfx_password or self.config.cert_pass
            data = Path(pfx_path).read_bytes()
            pwd = pfx_password.encode()
        priv_key, cert, add_certs = load_key_and_certificates(data, pwd, None)
        tmp = tempfile.NamedTemporaryFile(suffix=".pem", delete=False)
        pem_path = tmp.name
        tmp.close()
        with open(pem_path, "wb") as f:
            f.write(
                priv_key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
            )
            f.write(cert.public_bytes(Encoding.PEM))
            if add_certs:
                for ca in add_certs:
                    f.write(ca.public_bytes(Encoding.PEM))
        try:
            yield pem_path
        finally:
            os.remove(pem_path)

    def run(
        self,
        write: Callable[[str, bool], None] = lambda msg, log=True: None,
        running: Callable[[], bool] = lambda: True,
    ) -> None:
        """Download NFS-e documents until ``running`` returns ``False`` (local mode)."""
        cfg = self.config
        os.makedirs(cfg.output_dir, exist_ok=True)
        os.makedirs(cfg.log_dir, exist_ok=True)
        self._run_impl(
            pfx_path=cfg.cert_path,
            pfx_password=cfg.cert_pass,
            cnpj=cfg.cnpj,
            get_last_nsu=lambda: self.ler_ultimo_nsu(cfg.cnpj),
            save_last_nsu=lambda n: self.salvar_ultimo_nsu(n, cfg.cnpj),
            output_dir=cfg.output_dir,
            file_prefix=cfg.file_prefix,
            delay_seconds=int(cfg.delay_seconds),
            timeout=int(cfg.timeout),
            download_pdf=bool(cfg.download_pdf),
            on_file=None,
            write=write,
            running=running,
        )

    def run_supabase(
        self,
        pfx_bytes: bytes,
        pfx_password: str,
        cnpj: str,
        get_last_nsu: Callable[[], int],
        save_last_nsu: Callable[[int], None],
        on_file: Callable[
            [bytes, str, int, str, str, str], None
        ],  # xml_bytes, chave, nsu, ano, mes, filename
        delay_seconds: int = 10,
        timeout: int = 30,
        download_pdf: bool = False,
        write: Callable[[str, bool], None] = lambda msg, log=True: None,
        running: Callable[[], bool] = lambda: True,
    ) -> int:
        """
        Download NFS-e and call on_file for each document (Supabase mode).
        Returns last NSU reached.
        """
        return self._run_impl(
            pfx_path=None,
            pfx_password=pfx_password,
            pfx_bytes=pfx_bytes,
            cnpj=cnpj,
            get_last_nsu=get_last_nsu,
            save_last_nsu=save_last_nsu,
            output_dir=None,
            file_prefix="NFS-e",
            delay_seconds=delay_seconds,
            timeout=timeout,
            download_pdf=download_pdf,
            on_file=on_file,
            write=write,
            running=running,
        )

    def _run_impl(
        self,
        *,
        pfx_path: Optional[str],
        pfx_password: str,
        pfx_bytes: Optional[bytes],
        cnpj: str,
        get_last_nsu: Callable[[], int],
        save_last_nsu: Callable[[int], None],
        output_dir: Optional[str],
        file_prefix: str,
        delay_seconds: int,
        timeout: int,
        download_pdf: bool,
        on_file: Optional[Callable[[bytes, str, int, str, str, str], None]],
        write: Callable[[str, bool], None],
        running: Callable[[], bool],
    ) -> int:
        nsus_baixados: set[int] = set()
        nsu = get_last_nsu()
        nsu_maior_final = nsu

        with self.pfx_to_pem(
            pfx_path=pfx_path, pfx_password=pfx_password, pfx_bytes=pfx_bytes
        ) as pem_cert:
            self.session = requests.Session()
            sess = self.session
            sess.cert = pem_cert
            sess.verify = True
            pdf_dl = NFSePDFDownloader(sess, timeout) if download_pdf else None

            try:
                while running():
                    query_nsu = max(0, nsu - 1)
                    url = f"{self.BASE_URL}/{query_nsu:020d}?cnpj={cnpj}"
                    write(f"Consultando NSU {nsu} (consulta {query_nsu}) para CNPJ {cnpj}...", log=True)
                    try:
                        resp = sess.get(url, timeout=timeout)
                    except requests.exceptions.RequestException as e:
                        self.logger.error("Erro de conexão: %s", e)
                        write(f"Erro de conexão: {e}", log=True)
                        save_last_nsu(nsu)
                        break
                    if resp.status_code == 200:
                        resposta = resp.json()
                        documentos = resposta.get("LoteDFe", [])
                        if resposta.get("StatusProcessamento") == "DOCUMENTOS_LOCALIZADOS" and documentos:
                            documentos = sorted(documentos, key=lambda d: int(d.get("NSU", 0)))
                            nsu_maior = nsu
                            stop_loop = False
                            for nfse_item in documentos:
                                if not running():
                                    stop_loop = True
                                    break
                                nsu_item = int(nfse_item["NSU"])
                                chave = nfse_item["ChaveAcesso"]
                                if nsu_item in nsus_baixados:
                                    continue
                                nsus_baixados.add(nsu_item)
                                arquivo_xml = nfse_item["ArquivoXml"]
                                xml_gzip = base64.b64decode(arquivo_xml)
                                xml_bytes = gzip.decompress(xml_gzip)
                                ano, mes = self.extrair_ano_mes(xml_bytes)
                                filename = f"{file_prefix}_{ano}-{mes}_{chave}.xml"
                                write(f"NSU {nsu_item}", log=True)
                                if on_file:
                                    on_file(xml_bytes, chave, nsu_item, ano, mes, filename)
                                elif output_dir:
                                    filepath = os.path.join(output_dir, filename)
                                    with open(filepath, "wb") as fxml:
                                        fxml.write(xml_bytes)
                                    write(f"XML Baixado: {filepath}", log=True)
                                    if download_pdf and pdf_dl and running():
                                        pdf_file = os.path.join(
                                            output_dir,
                                            f"{file_prefix}_{ano}-{mes}_{chave}.pdf",
                                        )
                                        if pdf_dl.baixar(chave, pdf_file):
                                            write(f"PDF baixado: {pdf_file}", log=True)
                                        else:
                                            write(f"Falha ao baixar PDF: {chave}", log=True)
                                nsu_maior = max(nsu_maior, nsu_item)
                                save_last_nsu(nsu_maior + 1)
                            nsu_maior_final = nsu_maior
                            if stop_loop or not running():
                                save_last_nsu(max(1, nsu_maior))
                                break
                            nsu = nsu_maior + 1
                        else:
                            write("Resposta inesperada ou nenhum documento localizado.", log=True)
                            save_last_nsu(nsu)
                            break
                        write(f"Aguardando {delay_seconds} segundos...", log=True)
                        for _ in range(delay_seconds):
                            if not running():
                                break
                            time.sleep(1)
                    elif resp.status_code == 204:
                        write("Nenhuma nota encontrada. Fim da consulta.", log=True)
                        save_last_nsu(nsu)
                        break
                    else:
                        write(f"Erro: {resp.status_code} {resp.text}", log=True)
                        save_last_nsu(nsu)
                        break
            finally:
                sess.close()
                self.session = None

        write(f"Processo concluído. Total baixados: {len(nsus_baixados)}", log=True)
        return nsu_maior_final

    def close(self) -> None:
        """Close the internal requests session if it exists."""
        if self.session is not None:
            try:
                self.session.close()
            finally:
                self.session = None
