# NFSe Downloader

Aplicativo para download de NFS-e (Portal Nacional) via API e frontend web. Utiliza o mesmo Supabase do DocDelivery (tabelas `company_dfe_config`, `nfse_download_reports`, `nfse_download_files`, bucket `document-delivery`).

Documento de requisitos: [PRD-Novo-App-NFSe-API-Web.md](PRD-Novo-App-NFSe-API-Web.md).

## Estrutura

- **api/** – Backend FastAPI (Python): endpoints de download, jobs, configs e relatórios; autenticação JWT Supabase; núcleo de download em [api/core/nfse/](api/core/nfse/) (Portal Nacional). Teste de execução: [docs/TESTE_EXECUCAO.md](docs/TESTE_EXECUCAO.md).
- **web/** – Frontend Vite + React + TypeScript: login Supabase, Configurações, Execução (disparo + polling), Relatórios (listagem, filtros, download por signed URL e em lote).

## Como rodar em desenvolvimento

### API

```bash
cd api
pip install -r requirements.txt
cp .env.example .env   # preencher SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, JWT_SECRET
# Opcional: DFE_CERT_PASS_PLAIN (JSON), API_KEY
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

Documentação: http://localhost:8000/docs

### Frontend

```bash
cd web
npm install
cp .env.example .env   # VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY, VITE_API_URL=http://localhost:8000
npm run dev
```

## Deploy

### API (PaaS / container)

- **Variáveis de ambiente:** `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `JWT_SECRET` (obrigatórios). Opcional: `DFE_CERT_PASS_PLAIN`, `API_KEY`, `USE_JOBS_TABLE` (persistir jobs na tabela `nfse_jobs`; executar `docs/sql/nfse_jobs.sql` no Supabase antes).
- **Build:** não há build; executar com `uvicorn api.main:app --host 0.0.0.0 --port 8000` (ou a porta do PaaS).
- **Docker (exemplo):** criar `Dockerfile` na raiz ou em `api/` com base em `python:3.12-slim`, `pip install -r api/requirements.txt`, `CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]` (ajustar paths conforme contexto de build).

### Frontend (estático)

- **Build:** `cd web && npm run build`. Saída em `web/dist/`.
- **Variáveis em build:** `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_API_URL` (URL pública da API).
- Hospedar `web/dist` em Vercel, Netlify, S3+CloudFront, etc., apontando a API em `VITE_API_URL` e configurando CORS na API para a origem do frontend (a API já usa `allow_origins=["*"]` em desenvolvimento).

## Testes rápidos

- **Health:** `curl http://localhost:8000/health`
- **Swagger:** abrir http://localhost:8000/docs e testar endpoints com Bearer JWT (obter token após login no frontend ou via Supabase Auth).
