"""
Script de teste: usa .env da pasta api/, obtém um config_id do Supabase,
dispara POST /api/nfse/download e faz polling em GET /api/nfse/jobs/{id}.
Requer: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY e API_KEY no .env (ou JWT).
"""
import os
import sys
import time

# Garantir que api/ está no path e carregar .env (raiz do projeto e api/)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pathlib import Path
from dotenv import load_dotenv
_root = Path(__file__).resolve().parents[1]
load_dotenv(_root / ".env")
load_dotenv(Path(__file__).resolve().parent / ".env")

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
API_KEY = (os.environ.get("API_KEY") or "").strip()
API_BASE = os.environ.get("API_BASE", "http://localhost:8000")

def main():
    if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
        print("ERRO: Defina SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY no .env")
        return 1
    if API_KEY:
        print("API_KEY: definida")
    else:
        print("AVISO: API_KEY não definida; usando X-API-Key vazio (pode dar 401)")

    from supabase import create_client
    supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)
    r = supabase.table("company_dfe_config").select("id").eq("dfe_type", "nfse").eq("is_active", True).limit(1).execute()
    if not r.data or len(r.data) == 0:
        print("Nenhuma config NFS-e ativa no Supabase. Crie uma em company_dfe_config.")
        return 1
    config_id = r.data[0]["id"]
    print(f"Config de teste: {config_id}")

    import urllib.request
    import json

    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["X-API-Key"] = API_KEY

    req = urllib.request.Request(
        f"{API_BASE}/api/nfse/download",
        data=json.dumps({"config_id": config_id}).encode(),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status != 202:
                print(f"ERRO: POST download retornou {resp.status}")
                return 1
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        print(f"ERRO: POST download falhou: {e.code} {e.reason}")
        if e.fp:
            print(e.fp.read().decode())
        return 1
    except Exception as e:
        print(f"ERRO: API inacessível em {API_BASE}: {e}")
        return 1

    job_id = data.get("job_id")
    if not job_id:
        print("ERRO: Resposta sem job_id")
        return 1
    print(f"Job criado: {job_id}")

    for i in range(120):
        time.sleep(2)
        req2 = urllib.request.Request(f"{API_BASE}/api/nfse/jobs/{job_id}", headers=headers)
        if API_KEY:
            req2.add_header("X-API-Key", API_KEY)
        with urllib.request.urlopen(req2, timeout=10) as resp2:
            job = json.loads(resp2.read().decode())
        status = job.get("status")
        print(f"  [{i+1}] status={status}")
        if status == "success":
            print(f"Sucesso. report_id={job.get('report_id')} total_files={job.get('total_files')}")
            return 0
        if status == "error":
            print(f"Erro: {job.get('error_message')}")
            return 1
    print("Timeout aguardando conclusão do job")
    return 1

if __name__ == "__main__":
    sys.exit(main())
