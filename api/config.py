"""Load environment variables for the API."""
import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from api/ or project root
env_path = Path(__file__).resolve().parent / ".env"
if not env_path.exists():
    env_path = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(env_path)

SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
DFE_CERT_PASS_PLAIN = os.environ.get("DFE_CERT_PASS_PLAIN", "")  # Optional JSON: {"company_id": "password"}
API_KEY = os.environ.get("API_KEY", "")  # Optional: X-API-Key for integrators
JWT_SECRET = os.environ.get("JWT_SECRET", "")  # Supabase JWT Secret (Dashboard -> Settings -> API)
USE_JOBS_TABLE = os.environ.get("USE_JOBS_TABLE", "").lower() in ("1", "true", "yes")  # Persist jobs in Supabase table
