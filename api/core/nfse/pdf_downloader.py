"""
Stub for NFS-e PDF download from Portal Nacional.
When download_pdf is True, the main downloader uses this to fetch PDFs.
Minimal implementation: baixar returns False so PDF download is skipped
until a real implementation is added (same API as DocDelivery).
"""
from typing import Any


class NFSePDFDownloader:
    """Download PDF for a given NFS-e key. Stub: does not download."""

    def __init__(self, session: Any, timeout: int = 30):
        self.session = session
        self.timeout = timeout

    def baixar(self, chave: str, dest_path: str) -> bool:
        """Download PDF for chave to dest_path. Returns True if successful."""
        # Stub: PDF download not implemented; return False to skip
        return False
