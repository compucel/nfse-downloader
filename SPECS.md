# SPECS – NFSe Downloader (API + Web)

> Documento de especificação técnica. Fonte de verdade sobre arquitetura, endpoints, modelo de dados e estado de implementação. Baseado no [PRD-Novo-App-NFSe-API-Web.md](PRD-Novo-App-NFSe-API-Web.md).

---

## 1. Visão Geral

Aplicativo independente (repositório próprio) para download automatizado de NFS-e (Nota Fiscal de Serviço Eletrônica) do Portal Nacional, composto por:

- **API REST** (Python/FastAPI) — dispara e acompanha downloads em background, persiste resultados no Supabase.
- **Frontend Web** (React/TypeScript/Vite) — interface para gerenciar configurações, iniciar execuções e consultar relatórios.

O app **reutiliza o mesmo projeto Supabase** do DocDelivery (mesmas tabelas, mesmo auth, mesmo bucket de storage). Não altera o DocDelivery.

---

## 2. Arquitetura

```
┌─────────────────────────────────────────────────────────────┐
│                        Browser (User)                        │
│                                                             │
│  ┌──────────────────────┐     ┌────────────────────────┐   │
│  │   Frontend (React)   │────▶│   Supabase JS Client   │   │
│  │   web/src/           │     │   Auth + Tabelas +      │   │
│  │                      │     │   Storage (signed URLs) │   │
│  └──────────┬───────────┘     └────────────────────────┘   │
│             │ Bearer JWT                                     │
└─────────────┼───────────────────────────────────────────────┘
              │ HTTP REST
              ▼
┌─────────────────────────────┐
│      API (FastAPI)          │
│      api/                   │
│                             │
│  ┌──────────────────────┐   │
│  │  routes/nfse.py      │   │
│  │  (10 endpoints)      │   │
│  └──────────┬───────────┘   │
│             │               │
│  ┌──────────▼───────────┐   │
│  │  core/nfse_runner.py │   │   ┌─────────────────────────┐
│  │  (download worker)   │──────▶│  Portal Nacional        │
│  └──────────┬───────────┘   │   │  adn.nfse.gov.br/DFe    │
│             │               │   └─────────────────────────┘
│  ┌──────────▼───────────┐   │
│  │  core/auth.py        │   │   ┌─────────────────────────┐
│  │  core/dominio_boxe.py│──────▶│  Domínio/Thomson Reuters│
│  └──────────────────────┘   │   │  BOX-e (onvio.com.br)   │
└─────────────┬───────────────┘   └─────────────────────────┘
              │ supabase-py (service role)
              ▼
┌─────────────────────────────┐
│      Supabase               │
│  Tabelas (Postgres + RLS)   │
│  Storage (bucket            │
│  document-delivery)         │
└─────────────────────────────┘
```

---

## 3. Stack Técnico

| Camada | Tecnologia | Versão mínima |
|--------|-----------|---------------|
| **Backend** | Python + FastAPI + uvicorn | Python 3.12, FastAPI ≥ 0.109 |
| **Frontend** | React + TypeScript + Vite | React 19, TS ~5.9, Vite 7 |
| **Auth** | Supabase Auth (JWT HS256) | @supabase/supabase-js ≥ 2.98 |
| **Banco/Storage** | Supabase (Postgres + RLS + Storage) | — |
| **UI** | Tailwind CSS v4 | tailwindcss ≥ 4.2 |
| **Roteamento** | React Router v7 | react-router-dom ≥ 7.13 |
| **HTTP (frontend→API)** | fetch nativo (lib/api.ts) | — |
| **Certificado** | PFX/P12 via `cryptography` | cryptography ≥ 41 |
| **JWT (backend)** | PyJWT | PyJWT ≥ 2.8 |

### Dependências da API

```
fastapi>=0.109.0
uvicorn[standard]>=0.27.0
supabase>=2.0.0
requests>=2.28.0
cryptography>=41.0.0
python-dotenv>=1.0.0
PyJWT>=2.8.0
pytest>=7.0.0
```

---

## 4. Estrutura de Arquivos

```
nfse-downloader/
├── api/
│   ├── main.py                     # App FastAPI, CORS, routers
│   ├── config.py                   # Loader de variáveis de ambiente
│   ├── requirements.txt
│   ├── .env.example
│   ├── core/
│   │   ├── auth.py                 # JWT/API-Key validation, org permission
│   │   ├── nfse_runner.py          # Orquestrador principal do download
│   │   ├── dominio_boxe.py         # Integração Domínio/Thomson Reuters
│   │   └── nfse/
│   │       ├── downloader.py       # NFSeDownloader (Portal Nacional)
│   │       ├── config.py           # Config dataclass
│   │       ├── xml_parser.py       # parse_nfse_xml()
│   │       ├── storage.py          # upload_nfse_file() → Supabase bucket
│   │       └── reports.py          # create_report(), update_last_nsu()
│   ├── routes/
│   │   └── nfse.py                 # Todos os endpoints REST
│   └── tests/
│       └── test_reports_buffon.py
├── web/
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx                 # React Router setup
│   │   ├── lib/
│   │   │   ├── api.ts              # HTTP client (Bearer JWT)
│   │   │   └── supabase.ts         # Supabase client init
│   │   ├── contexts/
│   │   │   ├── Auth.tsx            # useAuth() hook
│   │   │   └── Org.tsx             # useOrg() hook
│   │   └── pages/
│   │       ├── Login.tsx
│   │       ├── Dashboard.tsx       # Layout + nav
│   │       ├── Configuracoes.tsx   # Listagem de configs
│   │       ├── ConfigForm.tsx      # Modal criar/editar config
│   │       ├── Execucao.tsx        # Disparar download + polling
│   │       ├── Relatorios.tsx      # Listagem + filtros + download
│   │       └── TesteBoxe.tsx       # Teste integração Domínio
│   ├── package.json
│   └── .env.example
├── docs/
│   ├── NFSE_RUNNER_INTEGRATION.md
│   ├── TESTE_EXECUCAO.md
│   └── sql/
│       ├── nfse_jobs.sql
│       └── nfse_download_files_columns.sql
└── scripts/
    └── upload_nfse_to_dominio_boxe.py
```

---

## 5. Modelo de Dados

Todas as tabelas existem no Supabase compartilhado com o DocDelivery. O novo app **não cria tabelas**, apenas consome.

### 5.1 `company_dfe_config`

| Coluna | Tipo | Descrição |
|--------|------|-----------|
| `id` | uuid PK | — |
| `company_id` | uuid FK → companies | — |
| `dfe_type` | text | `'nfse'` neste app |
| `cert_storage_path` | text | Path no bucket `document-delivery` |
| `cert_pass_encrypted` | text | Senha criptografada (fallback do env) |
| `last_nsu` | bigint | Último NSU baixado do Portal Nacional |
| `download_pdf` | boolean | Baixar PDF junto com XML |
| `delay_seconds` | int | Pausa entre chamadas ao portal |
| `timeout` | int | Timeout por requisição (segundos) |
| `is_active` | boolean | Config habilitada |
| `created_at` | timestamptz | — |
| `updated_at` | timestamptz | — |

**RLS:** org members → SELECT; managers+ → ALL.

### 5.2 `nfse_download_reports`

| Coluna | Tipo | Descrição |
|--------|------|-----------|
| `id` | uuid PK | — |
| `company_id` | uuid FK → companies | — |
| `org_id` | uuid FK → organizations | — |
| `started_at` | timestamptz | — |
| `finished_at` | timestamptz | — |
| `status` | text | `success` \| `error` |
| `period_start` | date | Menor data de emissão dos XMLs |
| `period_end` | date | Maior data de emissão dos XMLs |
| `total_files` | int | Quantidade de arquivos baixados |
| `total_value` | numeric | Soma dos valores das NFS-e |
| `error_message` | text | Mensagem de erro (quando status=error) |

**RLS:** org members → SELECT.

### 5.3 `nfse_download_files`

| Coluna | Tipo | Descrição |
|--------|------|-----------|
| `id` | uuid PK | — |
| `report_id` | uuid FK → nfse_download_reports | — |
| `company_id` | uuid FK → companies | — |
| `file_type` | text | `'xml'` ou `'pdf'` |
| `storage_path` | text | Path no bucket |
| `nfse_number` | text | Número da NFS-e |
| `emission_date` | date | Data de emissão |
| `value` | numeric | Valor da nota |
| `nsu` | bigint | NSU da nota |
| `situacao` | text | Situacao da nota |
| `municipio_emissor` | text | — |
| `tomador_cnpj_cpf` | text | — |
| `tomador_nome` | text | — |
| `tipo_nfse` | text | `'emitida'` \| `'tomada'` |

**RLS:** org members → SELECT via report.

### 5.4 `nfse_jobs` (opcional)

Tabela de jobs persistida no Supabase quando `USE_JOBS_TABLE=true`. Por padrão, jobs ficam em memória (`_jobs: dict`).

| Coluna | Tipo |
|--------|------|
| `job_id` | uuid PK |
| `config_id` | uuid |
| `status` | text |
| `report_id` | uuid |
| `total_files` | int |
| `error_message` | text |
| `started_at` | timestamptz |
| `finished_at` | timestamptz |

### 5.5 Tabelas de suporte (read-only pelo app)

- **`companies`** — `id`, `name`, `cnpj`, `org_id`
- **`organizations`** — `id`, `name`
- **`memberships`** — `user_id`, `org_id`, `role`

---

## 6. Storage (Supabase)

**Bucket:** `document-delivery`

| Tipo de arquivo | Path |
|----------------|------|
| Certificado PFX | `dfe/certs/{company_id}/certificado.pfx` |
| XML NFS-e | `{org_id}/{company_id}/nfse/{ano}/{mes}/NFS-e_{nsu}.xml` |
| PDF NFS-e | `{org_id}/{company_id}/nfse/{ano}/{mes}/NFS-e_{nsu}.pdf` |

Signed URLs para download: geradas pelo frontend via `supabase.storage.from('document-delivery').createSignedUrl(path, 300)`.

---

## 7. API – Endpoints

Base URL: `http://localhost:8000` (dev) / URL da API em produção.

### 7.1 Health Check

```
GET /health
GET /api/health
```

- Auth: nenhuma
- Response: `200 { "status": "ok" }`

---

### 7.2 POST /api/nfse/download

Inicia download em background.

- **Auth:** Bearer JWT (obrigatório)
- **Body:** `{ "config_id": "uuid" }`
- **Response 202:** `{ "job_id": "uuid", "status": "pending" }`
- **Response 409:** Config já tem job em execução
- **Response 403:** Usuário não pertence à org da config

**Fluxo interno:**
1. Valida JWT e permissão de org
2. Cria job em memória (ou tabela `nfse_jobs`)
3. Inicia `threading.Thread` com `run_nfse_download()`
4. Retorna 202 imediatamente

---

### 7.3 GET /api/nfse/jobs/{job_id}

Consulta estado de um job.

- **Auth:** Bearer JWT (obrigatório)
- **Response 200:**

```json
{
  "job_id": "uuid",
  "status": "pending | running | success | error",
  "report_id": "uuid | null",
  "total_files": 0,
  "error_message": "string | null",
  "started_at": "ISO8601 | null",
  "finished_at": "ISO8601 | null"
}
```

---

### 7.4 GET /api/nfse/configs

Lista configurações NFS-e acessíveis pelo usuário.

- **Auth:** Bearer JWT
- **Query params:** `org_id` (opcional)
- **Response 200:** array de configs com join em `companies(name, cnpj)`

```json
[
  {
    "id": "uuid",
    "company_id": "uuid",
    "companies": { "name": "Empresa X", "cnpj": "12345678000100" },
    "last_nsu": 1234,
    "delay_seconds": 60,
    "timeout": 30,
    "is_active": true,
    "download_pdf": false
  }
]
```

---

### 7.5 GET /api/nfse/reports

Lista relatórios de download com filtros.

- **Auth:** Bearer JWT
- **Query params:**

| Param | Tipo | Descrição |
|-------|------|-----------|
| `org_id` | uuid | Filtro por organização |
| `company_id` | uuid | Filtro por empresa |
| `competencia` | YYYY-MM | Filtro por mês/ano |
| `data_inicial` | YYYY-MM-DD | Filtro por data inicial |
| `data_final` | YYYY-MM-DD | Filtro por data final |
| `valor_min` | number | Filtro valor mínimo |
| `valor_max` | number | Filtro valor máximo |
| `situacao` | string | Situação da NFS-e |
| `municipio` | string | Município emissor |
| `tipo_nfse` | `emitida\|tomada` | Tipo da nota |
| `pessoa` | string | Tomador (nome/CNPJ) |
| `limit` | int | Paginação (padrão: 50) |
| `offset` | int | Paginação (padrão: 0) |

- **Response 200:** array de `nfse_download_reports` com `companies(name)`

---

### 7.6 GET /api/nfse/reports/{report_id}

Detalhes de um relatório + arquivos.

- **Auth:** Bearer JWT
- **Response 200:** relatório + array de `nfse_download_files`
- **Response 403:** usuário não pertence à org do relatório

---

### 7.7 Endpoints de Integração Domínio/BOX-e

| Método | Path | Descrição |
|--------|------|-----------|
| GET | `/api/nfse/boxe-test-setup` | Dados de setup para teste de integração |
| POST | `/api/nfse/boxe-test-validate-token` | Valida credenciais OAuth Domínio |
| POST | `/api/nfse/boxe-test-validate-key` | Valida integration key |
| POST | `/api/nfse/boxe-test-upload` | Envia NFS-e ao BOX-e Domínio |

Todos exigem Bearer JWT. Credenciais Domínio vêm no body ou das env vars (`DOMINIO_CLIENT_ID`, `DOMINIO_CLIENT_SECRET`, `DOMINIO_INTEGRATION_KEY`).

---

## 8. Autenticação e Autorização

### Frontend → API

```
Authorization: Bearer <supabase_session.access_token>
```

### Frontend → Supabase (direto)

Supabase JS Client com `VITE_SUPABASE_ANON_KEY`. RLS do Supabase aplica controle por org automaticamente.

### API – Validação JWT

- Arquivo: [api/core/auth.py](api/core/auth.py)
- Algoritmo: HS256
- Secret: variável `JWT_SECRET` (Dashboard Supabase → Settings → API → JWT Secret)
- Extrai `sub` (user_id) do payload
- Para cada `config_id` ou `report_id`: verifica se user pertence à org via `memberships`

### API Key (opcional)

- Header: `X-API-Key: <valor>`
- Configurada via env `API_KEY`
- Quando presente, bypass do JWT (acesso amplo)

### Respostas de erro de auth

| Código | Situação |
|--------|----------|
| `401` | Token ausente ou inválido |
| `403` | Usuário não pertence à org do recurso |

---

## 9. Core de Download

**Arquivo:** [api/core/nfse_runner.py](api/core/nfse_runner.py)

**Função principal:**
```python
run_nfse_download(
    supabase,
    config_id: str,
    write_callback,    # logger
    running_callback   # lambda: True (ou flag de cancelamento)
) -> dict
```

**Workflow interno:**
1. Busca config em `company_dfe_config` (join companies: cnpj, name, org_id)
2. Baixa certificado PFX do bucket via `cert_storage_path`
3. Resolve senha: `DFE_CERT_PASS_PLAIN[company_id]` (env) ou `cert_pass_encrypted` (DB)
4. Monta callbacks: `get_last_nsu`, `save_last_nsu`, `on_file`
5. Instancia `NFSeDownloader` e chama `run_supabase(pfx_bytes, pfx_password, cnpj, ...)`
6. Para cada XML recebido: `upload_nfse_file()` → bucket, `parse_nfse_xml()` → metadados
7. Cria registro em `nfse_download_reports` e entradas em `nfse_download_files`
8. Retorna: `{ report_id, total_files, status, error_message, started_at, finished_at }`

**Downloader (Portal Nacional):**
- Classe: `NFSeDownloader` — [api/core/nfse/downloader.py](api/core/nfse/downloader.py)
- Endpoint: `https://adn.nfse.gov.br/contribuintes/DFe`
- Usa certificado PFX para autenticação mTLS
- Controle de NSU para evitar redownload

---

## 10. Frontend – Telas e Fluxos

### Rotas (React Router)

| Rota | Componente | Descrição |
|------|-----------|-----------|
| `/` | Login | Login com Supabase Auth |
| `/dashboard` | Dashboard | Layout principal com nav |
| `/configuracoes` | Configuracoes | CRUD de configs NFS-e |
| `/execucao` | Execucao | Disparar download + polling |
| `/relatorios` | Relatorios | Relatórios + filtros + download |
| `/teste-boxe` | TesteBoxe | Teste integração Domínio |

### Contextos

- **`useAuth()`** — [web/src/contexts/Auth.tsx](web/src/contexts/Auth.tsx): `session`, `user`, `loading`, `signOut()`
- **`useOrg()`** — [web/src/contexts/Org.tsx](web/src/contexts/Org.tsx): `orgs`, `currentOrgId`, `setCurrentOrgId()`

### Fluxo de Execução (Execucao.tsx)

```
1. Carrega configs ativas (GET /api/nfse/configs)
2. Usuário seleciona config → clica "Iniciar download"
3. POST /api/nfse/download → recebe { job_id }
4. Polling GET /api/nfse/jobs/{job_id} a cada 2–5s
5. status === 'success' → exibe total_files + link relatório
   status === 'error'   → exibe error_message
```

### Configurações (Configuracoes.tsx + ConfigForm.tsx)

- Lista `company_dfe_config` (dfe_type='nfse') da org via Supabase direto
- Criar/Editar: upload PFX → bucket `dfe/certs/{company_id}/certificado.pfx`, insert/update `company_dfe_config`
- Excluir: delete com confirmação

### Relatórios (Relatorios.tsx)

- Filtros: empresa, competência, intervalo de datas, valor, situação, município, tipo, pessoa
- Tabela expansível → `nfse_download_files`
- Download individual: `supabase.storage.createSignedUrl(path, 300)`

---

## 11. Variáveis de Ambiente

### API (`api/.env`)

| Variável | Obrigatório | Descrição |
|----------|------------|-----------|
| `SUPABASE_URL` | Sim | URL do projeto Supabase |
| `SUPABASE_SERVICE_ROLE_KEY` | Sim | Service role key (não expor) |
| `JWT_SECRET` | Sim | JWT Secret do Supabase (Settings → API) |
| `DFE_CERT_PASS_PLAIN` | Condicional | JSON: `{"company_id": "senha"}`. Obrigatório se não usar `cert_pass_encrypted` |
| `API_KEY` | Não | Header X-API-Key para integradores |
| `USE_JOBS_TABLE` | Não | `true` para persistir jobs no Supabase (padrão: memória) |
| `DOMINIO_CLIENT_ID` | Não | OAuth Domínio (BOX-e) |
| `DOMINIO_CLIENT_SECRET` | Não | OAuth Domínio (BOX-e) |
| `DOMINIO_INTEGRATION_KEY` | Não | Integration key Domínio |

### Frontend (`web/.env`)

| Variável | Descrição |
|----------|-----------|
| `VITE_SUPABASE_URL` | URL do projeto Supabase |
| `VITE_SUPABASE_ANON_KEY` | Chave anon/public do Supabase |
| `VITE_API_URL` | URL base da API (ex.: `http://localhost:8000`) |

---

## 12. Execução Local (Dev)

### API

```bash
cd api
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env           # preencher variáveis
uvicorn main:app --reload --port 8000
# Swagger: http://localhost:8000/docs
```

### Frontend

```bash
cd web
npm install
cp .env.example .env           # preencher variáveis
npm run dev
# App: http://localhost:5173
```

---

## 13. Deploy

| Camada | Opção sugerida |
|--------|---------------|
| API | Docker / Railway / Render / Fly.io |
| Frontend | Vercel / Netlify / build estático |

### Dockerfile (API) — exemplo básico

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY api/ .
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Build Frontend

```bash
cd web && npm run build
# Servir pasta dist/ em qualquer CDN/hosting estático
```

---

## 14. Testes

### Testes automatizados (pytest)

```bash
cd api
pytest tests/test_reports_buffon.py -v
```

Requer: API rodando + Supabase creds configuradas + JWT válido.

**Casos cobertos:** autenticação obrigatória, estrutura de relatório, filtro por empresa, detalhe de relatório.

### Teste manual via Swagger

```
http://localhost:8000/docs
```

1. `GET /health` — verificar API rodando
2. `POST /api/nfse/download` com `config_id` válido
3. `GET /api/nfse/jobs/{job_id}` — acompanhar status
4. `GET /api/nfse/reports` — listar resultados

### Casos de teste (docs/TESTE_EXECUCAO.md)

- Download bem-sucedido (config válida, cert correto, NSU atualizado)
- Certificado incorreto → erro claro, sem expor senha
- Sem documentos novos → relatório com 0 arquivos
- Job concorrente para mesma config → 409 Conflict

---

## 15. Estado de Implementação

### Conformidade com PRD

| Requisito | Status | Observação |
|-----------|--------|-----------|
| RF-API-1: POST /api/nfse/download | Implementado | Retorna 202, inicia thread |
| RF-API-2: GET /api/nfse/jobs/{id} | Implementado | In-memory ou tabela |
| RF-API-3: GET /api/nfse/configs | Implementado | Filtro por org |
| RF-API-4: GET /api/nfse/reports | Implementado | Filtros avançados além do PRD |
| RF-API-5: GET /api/nfse/reports/{id} | Implementado | — |
| RF-API-6: GET /health | Implementado | — |
| RF-API-7: Auth JWT + API Key | Implementado | Ambos suportados |
| RF-API-8: Validação de org | Implementado | — |
| RF-WEB-1: Login Supabase | Implementado | — |
| RF-WEB-2: Seleção de org | Implementado | Contexto Org.tsx |
| RF-WEB-3: Listar configs | Implementado | — |
| RF-WEB-4: Criar/editar config | Implementado | Upload cert incluído |
| RF-WEB-5: Excluir config | Implementado | Com confirmação |
| RF-WEB-6: Execução + polling | Implementado | — |
| RF-WEB-7: Relatórios com filtros | Implementado | — |
| RF-WEB-8: Detalhe + download | Implementado | Signed URL |
| RF-WEB-9: Download em lote | Parcial | UI existe, múltiplas signed URLs |
| RF-WEB-10: Totais por competência | Parcial | Totais gerais implementados |
| RF-WEB-11: Layout responsivo | Parcial | Tailwind, sem testes explícitos |

### Extras implementados além do PRD

- **Integração Domínio/BOX-e** (4 endpoints + tela TesteBoxe): upload de NFS-e para Thomson Reuters Domínio via OAuth + integration key
- **Filtros avançados em /api/nfse/reports**: tipo_nfse, municipio, situacao, valor_min/max, pessoa (além do previsto no PRD)
- **Script direto de upload**: [scripts/upload_nfse_to_dominio_boxe.py](scripts/upload_nfse_to_dominio_boxe.py)

### Fora do escopo desta versão (PRD Seção 12)

- NF-e / NFC-e / CT-e
- Endpoints de CRUD de config na API (frontend usa Supabase direto)
- Alterações no DocDelivery

---

## 16. Referências

| Recurso | Caminho |
|---------|---------|
| PRD completo | [PRD-Novo-App-NFSe-API-Web.md](PRD-Novo-App-NFSe-API-Web.md) |
| Guia de integração do runner | [docs/NFSE_RUNNER_INTEGRATION.md](docs/NFSE_RUNNER_INTEGRATION.md) |
| Teste de execução manual | [docs/TESTE_EXECUCAO.md](docs/TESTE_EXECUCAO.md) |
| Como executar testes | [docs/COMO_EXECUTAR_TESTES.md](docs/COMO_EXECUTAR_TESTES.md) |
| SQL tabelas | [docs/sql/](docs/sql/) |
| Swagger (dev) | `http://localhost:8000/docs` |
