# CLAUDE.md – NFSe Downloader

Contexto essencial para trabalhar neste repositório. Leia antes de qualquer alteração.

---

## O que é este projeto

Aplicativo independente para download automatizado de NFS-e do Portal Nacional (`adn.nfse.gov.br`), composto por:

- `api/` — API REST Python/FastAPI que dispara downloads em background e persiste no Supabase
- `web/` — SPA React/TypeScript/Vite para gerenciar configurações, execuções e relatórios

**Reutiliza o mesmo Supabase do DocDelivery** (tabelas, auth, bucket). Não cria tabelas, não altera o DocDelivery.

Especificação completa em [SPECS.md](SPECS.md).

---

## Estrutura de pastas

```
api/
  main.py              # FastAPI app, CORS, registro de routers
  config.py            # Loader de env vars
  requirements.txt
  core/
    auth.py            # Valida JWT (HS256) e API Key; checa org membership
    nfse_runner.py     # Orquestrador: config → cert → download → report
    dominio_boxe.py    # Integração Thomson Reuters / BOX-e
    nfse/
      downloader.py    # NFSeDownloader – chamadas ao Portal Nacional
      xml_parser.py    # parse_nfse_xml() – extrai metadados do XML
      storage.py       # upload_nfse_file() – salva no bucket Supabase
      reports.py       # create_report(), update_last_nsu()
      config.py        # Config dataclass
  routes/
    nfse.py            # Todos os endpoints REST (10 endpoints)
  tests/
    test_reports_buffon.py

web/src/
  lib/api.ts           # HTTP client com Bearer JWT
  lib/supabase.ts      # Supabase JS client
  contexts/Auth.tsx    # useAuth() — sessão Supabase
  contexts/Org.tsx     # useOrg() — org selecionada
  pages/
    Login.tsx          # Login Supabase
    Dashboard.tsx      # Layout + navegação
    Configuracoes.tsx  # Listagem de configs NFS-e
    ConfigForm.tsx     # Modal criar/editar config
    Execucao.tsx       # Disparar download + polling de job
    Relatorios.tsx     # Relatórios + filtros + download
    TesteBoxe.tsx      # Teste integração Domínio
```

---

## Comandos para rodar localmente

### API

```bash
cd api
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env   # preencher variáveis obrigatórias
uvicorn main:app --reload --port 8000
# Swagger: http://localhost:8000/docs
```

### Frontend

```bash
cd web
npm install
cp .env.example .env   # preencher VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY, VITE_API_URL
npm run dev
# App: http://localhost:5173
```

### Testes

```bash
cd api
pytest tests/test_reports_buffon.py -v
```

---

## Variáveis de ambiente

### API (`api/.env`) — obrigatórias

| Variável | Descrição |
|----------|-----------|
| `SUPABASE_URL` | URL do projeto Supabase |
| `SUPABASE_SERVICE_ROLE_KEY` | Service role key — nunca expor no frontend |
| `JWT_SECRET` | JWT Secret do Supabase (Dashboard → Settings → API) |
| `DFE_CERT_PASS_PLAIN` | JSON `{"company_id": "senha_cert"}` — obrigatório se não usar `cert_pass_encrypted` no DB |

### API (`api/.env`) — opcionais

| Variável | Descrição |
|----------|-----------|
| `API_KEY` | Header `X-API-Key` para integradores |
| `USE_JOBS_TABLE` | `true` para persistir jobs na tabela `nfse_jobs` (padrão: memória) |
| `DOMINIO_CLIENT_ID/SECRET/INTEGRATION_KEY` | Integração Thomson Reuters BOX-e |

### Frontend (`web/.env`)

| Variável | Descrição |
|----------|-----------|
| `VITE_SUPABASE_URL` | URL do projeto Supabase |
| `VITE_SUPABASE_ANON_KEY` | Chave anon/public do Supabase |
| `VITE_API_URL` | URL base da API (ex.: `http://localhost:8000`) |

---

## Regras críticas

### Segurança
- **Nunca expor a senha do certificado** no frontend, em logs ou em responses da API. A senha fica exclusivamente em `DFE_CERT_PASS_PLAIN` (env) ou `cert_pass_encrypted` (DB).
- `SUPABASE_SERVICE_ROLE_KEY` é usada apenas no backend (`api/`). O frontend usa exclusivamente `VITE_SUPABASE_ANON_KEY`.
- Toda rota da API (exceto `/health`) exige `Authorization: Bearer <jwt>` ou `X-API-Key`.

### Autenticação e permissões
- JWT validado com HS256 usando `JWT_SECRET`. Lógica em `api/core/auth.py`.
- Antes de qualquer operação com `config_id` ou `report_id`, verificar se o usuário pertence à org via `memberships`. Retornar 403 se não autorizado.
- RLS do Supabase já aplica controle no frontend (acesso direto às tabelas via Supabase JS Client).

### Jobs de download
- Jobs rodam em `threading.Thread` dentro da API — nunca bloquear a requisição.
- Por padrão, estado em memória (`_jobs: dict`). Reiniciar a API perde jobs pendentes/running.
- Limitar 1 job `running` por `config_id` — retornar 409 se já houver um em execução.
- Ciclo de vida: `pending → running → success | error`.

### Banco de dados
- O app **não cria nem migra tabelas**. Todas as tabelas já existem no Supabase compartilhado com o DocDelivery.
- Nunca fazer `DELETE` ou `UPDATE` em `nfse_download_reports` ou `nfse_download_files` — essas tabelas são auditoria imutável.
- `last_nsu` em `company_dfe_config` controla o ponto de retomada do download; sempre atualizar ao concluir.

### Storage
- Bucket: `document-delivery`
- Caminhos obrigatórios:
  - Certificados: `dfe/certs/{company_id}/certificado.pfx`
  - XMLs/PDFs: `{org_id}/{company_id}/nfse/{ano}/{mes}/NFS-e_{nsu}.xml`
- Signed URLs expiram em 300s — gerar sob demanda, nunca persistir.

### Frontend
- Chamadas à API sempre com `Authorization: Bearer ${session.access_token}` — ver `web/src/lib/api.ts`.
- CRUD de configurações usa Supabase JS Client diretamente (sem passar pela API) — RLS aplica controle.
- Download de arquivos: `supabase.storage.from('document-delivery').createSignedUrl(path, 300)`.

---

## Tabelas Supabase usadas

| Tabela | Acesso | Descrição |
|--------|--------|-----------|
| `company_dfe_config` | SELECT/INSERT/UPDATE/DELETE | Configurações por empresa (dfe_type='nfse') |
| `nfse_download_reports` | SELECT + INSERT (via API) | Relatórios de execução |
| `nfse_download_files` | SELECT + INSERT (via API) | Arquivos por relatório |
| `companies` | SELECT | Nome, CNPJ, org_id |
| `organizations` | SELECT | Nome da org |
| `memberships` | SELECT | user_id, org_id, role |
| `nfse_jobs` | SELECT/INSERT/UPDATE | Opcional — quando USE_JOBS_TABLE=true |

---

## Fluxo principal (referência rápida)

```
POST /api/nfse/download { config_id }
  └─ valida JWT + org
  └─ cria job (pending)
  └─ thread: run_nfse_download(supabase, config_id)
       └─ busca config + empresa no Supabase
       └─ baixa cert PFX do bucket
       └─ resolve senha (env ou DB)
       └─ NFSeDownloader.run_supabase(pfx, senha, cnpj, callbacks...)
            └─ para cada XML: upload bucket + parse + insert nfse_download_files
       └─ create_report() → insert nfse_download_reports
       └─ atualiza last_nsu
  └─ job → success | error
  └─ retorna 202 { job_id, status: "pending" }

GET /api/nfse/jobs/{job_id}
  └─ retorna estado atual do job
```

---

## Endpoints resumidos

| Método | Path | Auth | Descrição |
|--------|------|------|-----------|
| GET | `/health` | Nenhuma | Health check |
| POST | `/api/nfse/download` | JWT | Inicia download (202) |
| GET | `/api/nfse/jobs/{id}` | JWT | Status do job |
| GET | `/api/nfse/configs` | JWT | Lista configs NFS-e |
| GET | `/api/nfse/reports` | JWT | Lista relatórios (filtros) |
| GET | `/api/nfse/reports/{id}` | JWT | Relatório + arquivos |
| GET | `/api/nfse/boxe-test-setup` | JWT | Setup Domínio |
| POST | `/api/nfse/boxe-test-validate-token` | JWT | Valida OAuth Domínio |
| POST | `/api/nfse/boxe-test-validate-key` | JWT | Valida integration key |
| POST | `/api/nfse/boxe-test-upload` | JWT | Upload NFS-e ao BOX-e |

---

## O que está fora do escopo

- NF-e, NFC-e, CT-e — versão futura
- CRUD de configurações via API — frontend usa Supabase direto
- Alterações no repositório DocDelivery
- Autenticação diferente de Supabase Auth no frontend
