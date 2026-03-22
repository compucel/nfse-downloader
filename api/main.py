"""NFSe API - Download NFS-e (Portal Nacional) + REST API."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import nfse

app = FastAPI(
    title="NFSe API",
    description="API para download de NFS-e (Portal Nacional) e gestão de configurações/relatórios.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(nfse.router, prefix="/api/nfse", tags=["nfse"])


@app.get("/health")
@app.get("/api/health")
def health():
    """Health check for load balancer (no auth)."""
    return {"status": "ok"}
