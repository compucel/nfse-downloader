"""DFe API - Download NFS-e, NF-e, NFC-e e CT-e + REST API."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import nfse, nfe, cte

app = FastAPI(
    title="DFe API",
    description="API para download de NFS-e (Portal Nacional), NF-e, NFC-e e CT-e (SEFAZ-RS).",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(nfse.router, prefix="/api/nfse", tags=["nfse"])
app.include_router(nfe.router, prefix="/api/nfe", tags=["nfe"])
app.include_router(cte.router, prefix="/api/cte", tags=["cte"])


@app.get("/health")
@app.get("/api/health")
def health():
    """Health check for load balancer (no auth)."""
    return {"status": "ok"}
