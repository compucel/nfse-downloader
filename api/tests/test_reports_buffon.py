"""
Teste automatizado do relatório de execução da empresa Buffon.

Pré-requisitos:
- API rodando (ex.: uvicorn api.main:app --port 8000)
- api/.env com: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, API_BASE (opcional, default http://localhost:8000)
- Autenticação para GET /api/nfse/reports (JWT obrigatório):
  - Opção A: TEST_JWT=<token> no .env (token de um usuário com acesso à org da Buffon)
  - Opção B: TEST_USER_EMAIL + TEST_USER_PASSWORD + SUPABASE_ANON_KEY (ou SUPABASE_SERVICE_ROLE_KEY)
    para obter sessão via Supabase Auth

Execução:
  cd api && python -m pytest tests/test_reports_buffon.py -v
  ou: pytest api/tests/test_reports_buffon.py -v
"""
import os
import sys
from pathlib import Path

import pytest

# Carregar .env da pasta api
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

API_BASE = os.environ.get("API_BASE", "http://localhost:8000").rstrip("/")


def _get_jwt() -> str | None:
    """Obtém JWT: TEST_JWT ou sign_in com TEST_USER_EMAIL/TEST_USER_PASSWORD."""
    token = os.environ.get("TEST_JWT", "").strip()
    if token:
        return token
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_ANON_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    email = os.environ.get("TEST_USER_EMAIL", "").strip()
    password = os.environ.get("TEST_USER_PASSWORD", "").strip()
    if not url or not key or not email or not password:
        return None
    try:
        from supabase import create_client
        client = create_client(url, key)
        r = client.auth.sign_in_with_password({"email": email, "password": password})
        if r.session and r.session.access_token:
            return r.session.access_token
    except Exception:
        pass
    return None


def _get_buffon_company_id() -> str | None:
    """Retorna company_id da empresa cujo nome contém 'Buffon' (case insensitive)."""
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        return None
    try:
        from supabase import create_client
        client = create_client(url, key)
        r = client.table("companies").select("id, name").ilike("name", "%buffon%").limit(5).execute()
        if r.data and len(r.data) > 0:
            return r.data[0]["id"]
    except Exception:
        pass
    return None


@pytest.fixture(scope="module")
def jwt():
    return _get_jwt()


@pytest.fixture(scope="module")
def buffon_company_id():
    return _get_buffon_company_id()


def test_reports_require_auth():
    """GET /api/nfse/reports sem auth retorna 401 ou 403."""
    import urllib.request
    import urllib.error
    req = urllib.request.Request(f"{API_BASE}/api/nfse/reports", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=5) as res:
            assert res.status in (401, 403), "Esperado 401/403 sem auth"
    except urllib.error.HTTPError as e:
        assert e.code in (401, 403)
    except OSError as e:
        if "Connection refused" in str(e) or "Errno" in str(e):
            pytest.skip("API não está rodando em " + API_BASE)
        raise


def test_reports_structure(jwt):
    """GET /api/nfse/reports retorna { reports, summary } com estrutura correta."""
    if not jwt:
        pytest.skip("Defina TEST_JWT ou TEST_USER_EMAIL+TEST_USER_PASSWORD+SUPABASE_ANON_KEY para testar com auth")
    import urllib.request
    import json
    req = urllib.request.Request(f"{API_BASE}/api/nfse/reports", method="GET")
    req.add_header("Authorization", f"Bearer {jwt}")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=10) as res:
        assert res.status == 200
        data = json.loads(res.read().decode())
    assert "reports" in data
    assert "summary" in data
    assert isinstance(data["reports"], list)
    assert "total_files" in data["summary"]
    assert "total_value" in data["summary"]


def test_reports_buffon_filter(jwt, buffon_company_id):
    """GET /api/nfse/reports?company_id=<buffon> retorna 200 e estrutura válida (relatório da execução Buffon)."""
    if not jwt:
        pytest.skip("Defina TEST_JWT ou TEST_USER_EMAIL+TEST_USER_PASSWORD para testar com auth")
    import urllib.request
    import json
    url = f"{API_BASE}/api/nfse/reports?limit=50"
    if buffon_company_id:
        url += f"&company_id={buffon_company_id}"
    req = urllib.request.Request(url, method="GET")
    req.add_header("Authorization", f"Bearer {jwt}")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=10) as res:
        assert res.status == 200
        data = json.loads(res.read().decode())
    assert "reports" in data
    assert "summary" in data
    assert isinstance(data["reports"], list)
    assert isinstance(data["summary"]["total_files"], (int, float))
    assert isinstance(data["summary"]["total_value"], (int, float))
    for r in data["reports"]:
        assert "id" in r
        assert "company_id" in r
        assert "started_at" in r
        assert "status" in r
        assert "total_files" in r
        assert "companies" in r
    if buffon_company_id and data["reports"]:
        for r in data["reports"]:
            assert r["company_id"] == buffon_company_id


def test_report_detail_buffon(jwt, buffon_company_id):
    """Se houver relatório da Buffon, GET /api/nfse/reports/{id} retorna detalhe com files."""
    if not jwt:
        pytest.skip("Defina TEST_JWT ou TEST_USER_EMAIL+TEST_USER_PASSWORD para testar com auth")
    import urllib.request
    import json
    url = f"{API_BASE}/api/nfse/reports?limit=5"
    if buffon_company_id:
        url += f"&company_id={buffon_company_id}"
    req = urllib.request.Request(url, method="GET")
    req.add_header("Authorization", f"Bearer {jwt}")
    with urllib.request.urlopen(req, timeout=10) as res:
        data = json.loads(res.read().decode())
    reports = data.get("reports") or []
    if not reports:
        pytest.skip("Nenhum relatório encontrado para a empresa Buffon (execute um download antes)")
    report_id = reports[0]["id"]
    req2 = urllib.request.Request(f"{API_BASE}/api/nfse/reports/{report_id}", method="GET")
    req2.add_header("Authorization", f"Bearer {jwt}")
    with urllib.request.urlopen(req2, timeout=10) as res2:
        assert res2.status == 200
        report = json.loads(res2.read().decode())
    assert report.get("id") == report_id
    assert "files" in report
    assert isinstance(report["files"], list)
