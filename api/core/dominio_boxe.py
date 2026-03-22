"""
Lógica de upload de NFS-e para a API Domínio (BOX-e).
Usa variáveis de ambiente: DOMINIO_CLIENT_ID, DOMINIO_CLIENT_SECRET,
DOMINIO_INTEGRATION_KEY ou DOMINIO_X_INTEGRATION_KEY, SUPABASE_*.
"""
import json
import os

import requests

AUTH_URL = "https://auth.thomsonreuters.com/oauth/token"
API_BASE = "https://api.onvio.com.br"
AUDIENCE = "409f91f6-dc17-44c8-a5d8-e0a1bafd8b67"
BUCKET = "document-delivery"


def get_dominio_token(client_id: str, client_secret: str) -> str:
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
    return r.json()["access_token"]


def get_dominio_integration_key(access_token: str, x_integration_key: str) -> str:
    """Obtém integrationKey via activation/enable."""
    headers = {"Authorization": f"Bearer {access_token}", "x-integration-key": x_integration_key}
    info = requests.get(
        f"{API_BASE}/dominio/integration/v1/activation/info",
        headers=headers,
        timeout=30,
    )
    if info.status_code != 200:
        raise RuntimeError(f"activation/info: {info.status_code} {info.text}")
    enable = requests.post(
        f"{API_BASE}/dominio/integration/v1/activation/enable",
        headers=headers,
        timeout=30,
    )
    enable.raise_for_status()
    return enable.json()["integrationKey"]


def upload_nfse_to_dominio_batch(
    access_token: str,
    integration_key: str,
    xml_bytes: bytes,
    filename: str,
    boxe: bool = True,
) -> dict:
    """Envia XML para POST /dominio/invoice/v3/batches."""
    url = f"{API_BASE}/dominio/invoice/v3/batches"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "x-integration-key": integration_key,
    }
    query_value = json.dumps({"boxeFile": boxe})
    files = {"file[]": (filename or "nfse.xml", xml_bytes, "application/xml")}
    data = {"query": (None, query_value)}
    r = requests.post(url, headers=headers, files=files, data=data, timeout=60)
    r.raise_for_status()
    return r.json()


def get_dominio_batch_status(access_token: str, integration_key: str, batch_id: str) -> dict:
    """Consulta GET /dominio/invoice/v3/batches/{id}."""
    url = f"{API_BASE}/dominio/invoice/v3/batches/{batch_id}"
    headers = {"Authorization": f"Bearer {access_token}", "x-integration-key": integration_key}
    r = requests.get(url, headers=headers, timeout=30)
    r.raise_for_status()
    return r.json()


def validate_token(client_id: str, client_secret: str) -> dict:
    """Valida credenciais OAuth; retorna { "ok": true } ou levanta exceção."""
    token = get_dominio_token(client_id, client_secret)
    return {"ok": True, "message": "Token obtido com sucesso"}


def validate_activation_key(
    client_id: str, client_secret: str, x_integration_key: str
) -> dict:
    """Valida chave do contador via activation/info; retorna dados do cliente."""
    token = get_dominio_token(client_id, client_secret)
    headers = {"Authorization": f"Bearer {token}", "x-integration-key": x_integration_key}
    r = requests.get(
        f"{API_BASE}/dominio/integration/v1/activation/info",
        headers=headers,
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    return {"ok": True, "data": data}


def _resolve_credentials(credentials: dict | None) -> tuple[str, str, str | None, str | None]:
    """Retorna (client_id, client_secret, integration_key, x_integration_key)."""
    if credentials:
        cid = (credentials.get("client_id") or "").strip()
        csec = (credentials.get("client_secret") or "").strip()
        ik = (credentials.get("integration_key") or "").strip() or None
        xik = (credentials.get("x_integration_key") or "").strip() or None
        if cid and csec:
            return cid, csec, ik or None, xik or None
    cid = os.environ.get("DOMINIO_CLIENT_ID", "").strip()
    csec = os.environ.get("DOMINIO_CLIENT_SECRET", "").strip()
    ik = os.environ.get("DOMINIO_INTEGRATION_KEY", "").strip() or None
    xik = os.environ.get("DOMINIO_X_INTEGRATION_KEY", "").strip() or None
    return cid, csec, ik, xik


def run_upload_from_storage(
    supabase_client,
    storage_path: str,
    boxe: bool = True,
    check_status: bool = True,
    credentials: dict | None = None,
) -> dict:
    """
    Executa o fluxo completo: token, integration key (se necessário), download do bucket,
    POST batches, opcionalmente GET status.
    Credenciais: credentials (client_id, client_secret, integration_key ou x_integration_key)
    ou variáveis de ambiente.
    Retorna dict com batch_response, batch_id, status_response (se check_status).
    """
    client_id, client_secret, integration_key, x_integration_key = _resolve_credentials(credentials)

    if not client_id or not client_secret:
        raise ValueError("Informe Client ID e Client Secret (formulário ou variáveis de ambiente)")
    if not integration_key and not x_integration_key:
        raise ValueError("Informe integrationKey ou x-integration-key (formulário ou variáveis de ambiente)")

    token = get_dominio_token(client_id, client_secret)
    if not integration_key and x_integration_key:
        integration_key = get_dominio_integration_key(token, x_integration_key)

    raw = supabase_client.storage.from_(BUCKET).download(storage_path)
    filename = os.path.basename(storage_path) or "nfse.xml"
    batch_response = upload_nfse_to_dominio_batch(token, integration_key, raw, filename, boxe=boxe)
    batch_id = (
        batch_response.get("id")
        or batch_response.get("batchId")
        or batch_response.get("batch_id")
    )
    if not batch_id:
        for k, v in batch_response.items():
            if isinstance(v, str) and ("id" in k.lower() or "batch" in k.lower()):
                batch_id = v
                break

    out = {"batch_response": batch_response, "batch_id": batch_id}
    if check_status and batch_id:
        try:
            out["status_response"] = get_dominio_batch_status(token, integration_key, str(batch_id))
        except Exception as e:
            out["status_error"] = str(e)
    return out
