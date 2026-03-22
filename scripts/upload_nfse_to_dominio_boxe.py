#!/usr/bin/env python3
"""
Script para executar o teste de upload de uma NFS-e para a API Domínio (BOX-e).

Uso (a partir da raiz do projeto, com pip install -r api/requirements.txt):
  python scripts/upload_nfse_to_dominio_boxe.py --storage-path "org_id/company_id/nfse/2024/01/arquivo.xml"

Requer no .env (api/.env ou raiz):
  SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY
  DOMINIO_CLIENT_ID, DOMINIO_CLIENT_SECRET
  DOMINIO_INTEGRATION_KEY  (ou DOMINIO_X_INTEGRATION_KEY para obter via activation/enable)

Audience OAuth fixo: 409f91f6-dc17-44c8-a5d8-e0a1bafd8b67
"""
import argparse
import json
import os
import sys
from pathlib import Path

# Carregar .env da api/ ou raiz
_root = Path(__file__).resolve().parents[1]
_env_api = _root / "api" / ".env"
_env_root = _root / ".env"
if _env_api.exists():
    import dotenv
    dotenv.load_dotenv(_env_api)
elif _env_root.exists():
    import dotenv
    dotenv.load_dotenv(_env_root)

try:
    import requests
except ImportError:
    print("Erro: instale requests (pip install requests)", file=sys.stderr)
    sys.exit(1)

AUTH_URL = "https://auth.thomsonreuters.com/oauth/token"
API_BASE = "https://api.onvio.com.br"
AUDIENCE = "409f91f6-dc17-44c8-a5d8-e0a1bafd8b67"
BUCKET = "document-delivery"


def get_token(client_id: str, client_secret: str) -> str:
    """Obtém access token OAuth 2.0 (client_credentials)."""
    r = requests.post(
        AUTH_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "audience": AUDIENCE,
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    return data["access_token"]


def get_integration_key(token: str, x_integration_key: str) -> str:
    """Obtém integrationKey via activation/info e activation/enable."""
    headers = {"Authorization": f"Bearer {token}", "x-integration-key": x_integration_key}
    # Opcional: GET activation/info para validar
    info = requests.get(
        f"{API_BASE}/dominio/integration/v1/activation/info",
        headers=headers,
        timeout=30,
    )
    if info.status_code != 200:
        print(f"activation/info: {info.status_code} {info.text}", file=sys.stderr)
        sys.exit(1)
    enable = requests.post(
        f"{API_BASE}/dominio/integration/v1/activation/enable",
        headers=headers,
        timeout=30,
    )
    enable.raise_for_status()
    data = enable.json()
    return data["integrationKey"]


def download_from_supabase(storage_path: str) -> bytes:
    """Baixa arquivo do bucket document-delivery no Supabase."""
    url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not url or not key:
        print("Erro: defina SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY no .env", file=sys.stderr)
        sys.exit(1)
    try:
        from supabase import create_client
    except ImportError:
        print("Erro: instale supabase (pip install supabase). Ex.: pip install -r api/requirements.txt", file=sys.stderr)
        sys.exit(1)
    client = create_client(url, key)
    raw = client.storage.from_(BUCKET).download(storage_path)
    return raw


def upload_batch(token: str, integration_key: str, xml_bytes: bytes, filename: str, boxe: bool = True) -> dict:
    """Envia XML para POST /dominio/invoice/v3/batches com boxeFile."""
    url = f"{API_BASE}/dominio/invoice/v3/batches"
    headers = {
        "Authorization": f"Bearer {token}",
        "x-integration-key": integration_key,
    }
    query_value = json.dumps({"boxeFile": boxe})
    files = {"file[]": (filename or "nfse.xml", xml_bytes, "application/xml")}
    data = {"query": (None, query_value)}
    r = requests.post(url, headers=headers, files=files, data=data, timeout=60)
    r.raise_for_status()
    return r.json()


def get_batch_status(token: str, integration_key: str, batch_id: str) -> dict:
    """Consulta GET /dominio/invoice/v3/batches/{id}."""
    url = f"{API_BASE}/dominio/invoice/v3/batches/{batch_id}"
    headers = {"Authorization": f"Bearer {token}", "x-integration-key": integration_key}
    r = requests.get(url, headers=headers, timeout=30)
    r.raise_for_status()
    return r.json()


def main():
    parser = argparse.ArgumentParser(description="Upload de uma NFS-e para a API Domínio (BOX-e)")
    parser.add_argument("--storage-path", required=True, help="storage_path do arquivo no bucket document-delivery")
    parser.add_argument("--no-boxe", action="store_true", help="Enviar com boxeFile: false")
    parser.add_argument("--check-status", action="store_true", help="Após envio, consultar status do lote")
    args = parser.parse_args()

    client_id = os.environ.get("DOMINIO_CLIENT_ID", "")
    client_secret = os.environ.get("DOMINIO_CLIENT_SECRET", "")
    integration_key = os.environ.get("DOMINIO_INTEGRATION_KEY", "")
    x_integration_key = os.environ.get("DOMINIO_X_INTEGRATION_KEY", "")

    if not client_id or not client_secret:
        print("Erro: defina DOMINIO_CLIENT_ID e DOMINIO_CLIENT_SECRET no .env", file=sys.stderr)
        sys.exit(1)
    if not integration_key and not x_integration_key:
        print("Erro: defina DOMINIO_INTEGRATION_KEY ou DOMINIO_X_INTEGRATION_KEY no .env", file=sys.stderr)
        sys.exit(1)

    print("Obtendo token OAuth...")
    token = get_token(client_id, client_secret)
    if not integration_key and x_integration_key:
        print("Obtendo integrationKey via activation/enable...")
        integration_key = get_integration_key(token, x_integration_key)

    print("Baixando XML do Supabase...")
    xml_bytes = download_from_supabase(args.storage_path)
    filename = os.path.basename(args.storage_path) or "nfse.xml"
    print(f"Enviando {len(xml_bytes)} bytes para API Domínio (boxeFile={not args.no_boxe})...")
    result = upload_batch(token, integration_key, xml_bytes, filename, boxe=not args.no_boxe)
    print("Resposta:", json.dumps(result, indent=2, ensure_ascii=False))
    batch_id = result.get("id") or result.get("batchId") or result.get("batch_id")
    if not batch_id:
        # Algumas APIs retornam o id em outro campo
        for k, v in result.items():
            if "id" in k.lower() or "batch" in k.lower():
                batch_id = v
                break
    if args.check_status and batch_id:
        print("Consultando status do lote...")
        status_result = get_batch_status(token, integration_key, str(batch_id))
        print("Status:", json.dumps(status_result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
