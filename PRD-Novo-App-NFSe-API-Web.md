# PRD – Novo Aplicativo: API de Download NFS-e + Frontend Web

**Versão:** 1.0  
**Data:** Março 2025  
**Escopo inicial:** NFS-e (Portal Nacional). Mesmo Supabase do DocDelivery. Projeto em repositório separado.

**Para criar o projeto usando o chat em um novo repositório:** use a **Seção 15 – Orientações detalhadas para criação do projeto**, que contém estrutura de pastas, endpoints, reutilização do script NFSe, variáveis de ambiente, telas do frontend e ordem de implementação (checklist).

---

## 1. Visão e objetivos

### 1.1 Visão

Construir um **novo aplicativo** (repositório próprio) composto por:

- **API REST (Python/FastAPI)** com todos os endpoints necessários para disparar e acompanhar o download de NFS-e (Portal Nacional), persistindo no mesmo Supabase do DocDelivery.
- **Frontend web** que se conecta ao **Supabase** e oferece gestão de **configurações**, **execuções** e **relatórios** dos arquivos baixados, alinhado ao módulo **Download DFe** do app atual (DocDelivery).

O aplicativo atual (DocDelivery) **não será alterado**. O novo app é um produto à parte que reutiliza o mesmo banco, auth e regras de negócio (tabelas `company_dfe_config`, `nfse_download_reports`, `nfse_download_files`).

### 1.2 Objetivos

- Permitir **executar o download de NFS-e pelo browser** (sem rodar script local).
- Oferecer **API** para integrações (cron, outros sistemas).
- **Configurações:** listar, criar, editar e excluir configurações de DFe por empresa (NFS-e), incluindo upload de certificado e parâmetros (delay, timeout, etc.).
- **Execuções:** disparar download por configuração e acompanhar status em tempo real.
- **Relatórios:** listar execuções (relatórios) com filtros (empresa, competência), expandir para ver arquivos e baixar XMLs do storage.

---

## 2. Contexto: módulo Download DFe do app atual

O DocDelivery já possui a página **Download DFe** (`/app/download-dfe`) com três abas:

| Aba | Função no app atual | No novo app |
|-----|---------------------|-------------|
| **Configuração** | CRUD em `company_dfe_config`; upload de certificado no bucket `document-delivery`; tipo DFe (NFS-e, NF-e, CT-e). | Replicar para **NFS-e**: listar, criar, editar, excluir configs; upload de cert; parâmetros. |
| **Execução** | Exibe comandos CLI para rodar scripts localmente; lista “últimas execuções” a partir dos relatórios. | Disparar download **via API** (botão “Iniciar”); mostrar status (pending/running/success/error) e resultado. |
| **Relatórios** | Lista `nfse_download_reports` e `nfe_download_reports` com filtros (empresa, competência); expande para `nfse_download_files` / `nfe_download_files`; download via signed URL. | Mesma lógica para **NFS-e**: listar relatórios, filtrar, expandir arquivos, baixar do storage. |

Tabelas Supabase utilizadas (e que o novo app usará):

- **company_dfe_config** – configuração por empresa e tipo DFe (cert_storage_path, last_nsu, delay_seconds, timeout, is_active, etc.).
- **nfse_download_reports** – resumo por execução (company_id, org_id, started_at, finished_at, status, period_start, period_end, total_files, total_value, error_message).
- **nfse_download_files** – cada arquivo (report_id, company_id, file_type, storage_path, nfse_number, emission_date, value, nsu).

RLS: membros da org veem configs e relatórios da org; apenas managers+ alteram configs. O frontend do novo app usará o **mesmo Supabase Auth** (login do usuário) e respeitará as mesmas políticas.

---

## 3. Usuários e casos de uso

| Persona | Descrição | Casos de uso |
|---------|-----------|--------------|
| **Operador/contador** | Usuário que precisa baixar NFS-e das empresas da organização. | Fazer login; escolher configuração (empresa); clicar em “Iniciar download”; acompanhar status; ver relatórios e baixar XMLs. |
| **Gestor** | Responsável por configurar certificados e parâmetros. | Criar/editar/excluir configuração NFS-e por empresa; fazer upload do certificado; ajustar delay/timeout. |
| **Integrador** | Sistema externo ou cron que automatiza o download. | Chamar a API com autenticação (API Key ou JWT); disparar download; consultar status do job; obter report_id ao concluir. |

**Casos de uso principais**

- **UC1 – Login:** usuário faz login com Supabase Auth (e-mail/senha ou magic link) no frontend do novo app.
- **UC2 – Listar e escolher organização:** se o modelo tiver múltiplas orgs (como o DocDelivery), usuário escolhe a org ativa; dados (empresas, configs, relatórios) são filtrados por org.
- **UC3 – Gerenciar configurações:** listar configs NFS-e ativas da org; criar nova config (empresa, tipo NFS-e, upload cert, senha, parâmetros); editar; excluir.
- **UC4 – Executar download pelo browser:** usuário seleciona uma configuração e clica em “Iniciar download”; frontend chama a API; exibe status (pending → running → success/error) e, ao fim, total de arquivos e link para o relatório.
- **UC5 – Consultar relatórios:** listar execuções (nfse_download_reports) com filtros por empresa e competência; expandir relatório para ver arquivos (nfse_download_files); baixar um ou vários XMLs via signed URL do bucket.
- **UC6 – Execução via API:** cliente autenticado envia POST com config_id; recebe job_id; faz GET no job até status success/error e usa report_id para integração.

---

## 4. Requisitos funcionais

### 4.1 API (backend Python/FastAPI)

A API deve rodar como serviço separado (ex.: container ou PaaS). Ela usa as mesmas variáveis de ambiente do script NFSe atual (SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, opcionalmente DFE_CERT_PASS_PLAIN) e reutiliza a lógica de download existente (Portal Nacional, certificado, NSU, upload no bucket, inserção em reports/files).

| ID | Requisito | Prioridade |
|----|-----------|------------|
| RF-API-1 | **POST /api/nfse/download** – Body: `{ "config_id": "uuid" }`. Resposta **202 Accepted** com `{ "job_id": "uuid", "status": "pending" }`. Dispara o download em background. | Obrigatório |
| RF-API-2 | **GET /api/nfse/jobs/{job_id}** – Retornar `status` (pending \| running \| success \| error), `report_id` (quando success), `total_files`, `error_message`, `started_at`, `finished_at`. | Obrigatório |
| RF-API-3 | **GET /api/nfse/configs** – Listar configurações NFS-e ativas (da org do usuário ou todas acessíveis). Resposta: id, company_id, companies(name, cnpj), last_nsu, delay_seconds, timeout, is_active. Exige autenticação (JWT Supabase). | Obrigatório |
| RF-API-4 | **GET /api/nfse/reports** – Listar relatórios (nfse_download_reports) com filtros opcionais (company_id, org_id, competência). Paginação recomendada. Exige auth. | Obrigatório |
| RF-API-5 | **GET /api/nfse/reports/{report_id}** – Detalhes do relatório e lista de arquivos (nfse_download_files: storage_path, nfse_number, emission_date, value, nsu). Exige auth e permissão (org). | Obrigatório |
| RF-API-6 | **GET /health** (ou /api/health) – Health check sem autenticação para load balancer. | Obrigatório |
| RF-API-7 | Autenticação: aceitar **JWT do Supabase** (Bearer) para chamadas do frontend; opcionalmente **API Key** (header) para integradores. Rejeitar 401 quando não autenticado. | Obrigatório |
| RF-API-8 | Validação de permissão: para config_id e report_id, garantir que a config/relatório pertence a uma empresa da org do usuário (via membership). | Obrigatório |

Não está no escopo desta versão: endpoints para CRUD de configuração (o frontend pode usar o **Supabase Client** diretamente contra `company_dfe_config`, respeitando RLS). Se desejável no futuro, pode-se adicionar endpoints de config na API.

### 4.2 Frontend web

O frontend é uma aplicação web (SPA ou SSR) que se conecta ao **Supabase** (mesmo projeto do DocDelivery) para auth, leitura/escrita em `company_dfe_config`, leitura de `nfse_download_reports` e `nfse_download_files`, e uso do Storage para signed URLs. As chamadas de **execução** (disparar download e consultar job) são feitas à **API** do novo app.

| ID | Requisito | Prioridade |
|----|-----------|------------|
| RF-WEB-1 | **Login** com Supabase Auth (e-mail/senha ou magic link). Logout. | Obrigatório |
| RF-WEB-2 | **Seleção de organização** (se o produto tiver múltiplas orgs): dropdown ou contexto com org ativa; listagens filtradas por org. | Obrigatório (se modelo multi-org) |
| RF-WEB-3 | **Configurações (NFS-e):** listar configs da org em tabela (empresa, tipo, last_nsu, ativo, ações). Botão “Nova configuração”. | Obrigatório |
| RF-WEB-4 | **Criar/editar configuração:** formulário com empresa (select), tipo DFe (NFS-e fixo nesta versão), upload de certificado (.pfx), campo senha do certificado (ou referência a env), last_nsu, download_pdf, delay_seconds, timeout, is_active. Salvar em `company_dfe_config`; certificado em `document-delivery` em path consistente (ex.: `dfe/certs/{company_id}/certificado.pfx`). | Obrigatório |
| RF-WEB-5 | **Excluir configuração** com confirmação. | Obrigatório |
| RF-WEB-6 | **Execução:** seção com select de configuração (lista de configs ativas) e botão “Iniciar download”. Ao clicar: POST /api/nfse/download com config_id; exibir job_id e fazer polling em GET /api/nfse/jobs/{job_id} até status success ou error. Exibir resultado (total de arquivos, link para relatório ou mensagem de erro). | Obrigatório |
| RF-WEB-7 | **Relatórios:** listar nfse_download_reports com filtros (empresa, competência Mês/Ano). Colunas: empresa, período (period_start–period_end), total de arquivos, valor total, status, data/hora execução. Ordenação por started_at decrescente. | Obrigatório |
| RF-WEB-8 | **Detalhe do relatório:** ao expandir ou abrir um relatório, carregar nfse_download_files (nfse_number, emission_date, value, nsu, storage_path). Permitir baixar arquivo individual via signed URL (Supabase Storage). | Obrigatório |
| RF-WEB-9 | **Download em lote:** seleção de múltiplos arquivos de um ou mais relatórios e ação “Baixar selecionados” (múltiplas signed URLs). | Desejável |
| RF-WEB-10 | Totais gerais (e por competência quando filtro ativo) na tela de relatórios. | Desejável |
| RF-WEB-11 | Layout responsivo e acessível (desktop e tablet). | Desejável |

---

## 5. Requisitos não funcionais

| ID | Requisito |
|----|-----------|
| RNF-1 | API: resposta do POST /api/nfse/download (202) em &lt; 2 s; GET /jobs/{id} em &lt; 500 ms em condições normais. |
| RNF-2 | Download em background: suportar execuções longas (até 30+ min) sem perder estado; job persistido (em memória ou em tabela/Redis). |
| RNF-3 | Frontend: primeira carga utilizável em &lt; 5 s em rede típica. |
| RNF-4 | Segurança: senha do certificado nunca exposta no frontend nem em logs; uso apenas de env (DFE_CERT_PASS_PLAIN) ou campo criptografado no Supabase. |
| RNF-5 | Documentação da API: OpenAPI (Swagger) em /docs; README com como rodar API e frontend e como testar. |

---

## 6. Stack técnico sugerido

| Camada | Tecnologia |
|--------|------------|
| **Backend (API)** | Python 3.12+, FastAPI, uvicorn. Reutilizar lógica do script NFSe (scripts/nfse-python no repositório DocDelivery): núcleo de download (Portal Nacional, cert, NSU, callbacks), storage upload, reports. |
| **Frontend** | React ou Vue 3 com TypeScript; ou Next.js. Supabase JS Client para auth, tabelas e storage. Chamadas à API via fetch/axios. |
| **Auth** | Supabase Auth (mesmo projeto). API valida JWT Supabase; opcional API Key para integradores. |
| **Banco e storage** | Mesmo projeto Supabase: tabelas existentes + bucket document-delivery. |
| **Deploy** | API: Docker ou PaaS (Railway, Render, Fly.io). Frontend: build estático (Vercel, Netlify) ou servido junto; variável de ambiente com URL da API. |

---

## 7. Fluxos de alto nível

### 7.1 Fluxo “Executar download pelo browser”

1. Usuário faz login no frontend (Supabase Auth).
2. (Se multi-org) Seleciona organização.
3. Abre a área de “Execução”; frontend carrega lista de configs (GET /api/nfse/configs ou direto Supabase em company_dfe_config com RLS).
4. Usuário escolhe uma configuração e clica “Iniciar download”.
5. Frontend envia POST /api/nfse/download com `{ "config_id": "..." }` (Bearer JWT). Recebe 202 e job_id.
6. Frontend faz polling em GET /api/nfse/jobs/{job_id} a cada 2–5 s até status success ou error.
7. Exibe resultado (total de arquivos, report_id, link para relatório ou mensagem de erro).

### 7.2 Fluxo “Configurações”

1. Usuário acessa “Configurações”.
2. Frontend lista company_dfe_config (dfe_type = 'nfse') da org via Supabase (RLS aplicado).
3. Criar: preenche formulário (empresa, upload cert, senha, parâmetros); upload do cert para document-delivery; insert em company_dfe_config.
4. Editar: mesmo formulário com dados atuais; update em company_dfe_config e, se novo arquivo, update no storage.
5. Excluir: delete em company_dfe_config (e opcionalmente remover arquivo do storage).

### 7.3 Fluxo “Relatórios”

1. Usuário acessa “Relatórios”.
2. Frontend consulta nfse_download_reports (com join em companies) filtrado por org_id e opcionalmente company_id e competência.
3. Exibe tabela; ao expandir uma linha, carrega nfse_download_files daquele report_id.
4. Para cada arquivo, botão “Baixar” gera signed URL do bucket (storage_path) e inicia download no browser.

### 7.4 Fluxo “Integração via API”

1. Cliente (cron, outro sistema) envia POST /api/nfse/download com API Key (ou JWT) e body `{ "config_id": "..." }`.
2. Recebe 202 e job_id.
3. Cliente faz GET /api/nfse/jobs/{job_id} até status success ou error; usa report_id e total_files para próximos passos.

---

## 8. Modelo de dados (referência)

As tabelas já existem no Supabase. Resumo para o novo app (somente NFS-e):

- **company_dfe_config** – id, company_id, dfe_type ('nfse'), cert_storage_path, cert_pass_encrypted, last_nsu, download_pdf, delay_seconds, timeout, is_active, created_at, updated_at. RLS: org members SELECT; managers+ ALL.
- **nfse_download_reports** – id, company_id, org_id, started_at, finished_at, status, period_start, period_end, total_files, total_value, error_message. RLS: org members SELECT.
- **nfse_download_files** – id, report_id, company_id, file_type, storage_path, nfse_number, emission_date, value, nsu. RLS: org members SELECT via report.
- **companies** – id, name, cnpj, org_id, ... (para listagens e filtros).
- **organizations** e **memberships** – para auth e filtro por org.

Bucket **document-delivery**: path dos XMLs no formato `{org_id}/{company_id}/nfse/{ano}/{mes}/NFS-e_....xml`. Certificados em `dfe/certs/{company_id}/certificado.pfx` (ou conforme convenção atual).

---

## 9. Autenticação e autorização

- **Frontend:** Supabase Auth. Após login, o cliente usa session (JWT) para chamar a API e para acessar tabelas/storage via Supabase Client (RLS aplicado).
- **API:**  
  - **JWT (Bearer):** validar assinatura e claims com o JWT secret do Supabase; extrair user_id; para config_id e report_id, verificar se o usuário pertence à org da empresa/relatório (consulta a memberships/companies).  
  - **API Key (opcional):** header X-API-Key; comparar com valor em env; pode ser usado para integradores com permissão ampla ou por config_id.
- **Senha do certificado:** não trafegar no frontend; usar DFE_CERT_PASS_PLAIN no backend (env) ou cert_pass_encrypted na config (Supabase).

---

## 10. Métricas de sucesso

- Downloads de NFS-e executados pelo browser (contagem por período).
- Uso da API por pelo menos um integrador (cron ou outro sistema).
- Percentual de jobs concluídos com status success.
- Conclusão do fluxo “Iniciar download” no browser sem necessidade de suporte.

---

## 11. Riscos e dependências

| Risco | Mitigação |
|-------|-----------|
| Portal Nacional instável ou lento | Timeouts configuráveis; mensagem clara de erro no frontend. |
| Certificado ou senha incorretos | Mensagem objetiva (sem expor senha); orientar a conferir config. |
| Múltiplas execuções simultâneas para a mesma config | Limitar 1 job “running” por config_id (fila ou 409 Conflict). |
| **Dependência** | Código e ambiente do script NFSe (DocDelivery); manter compatibilidade com tabelas e storage. |

---

## 12. Escopo fora desta versão

- NF-e/NFC-e (tabelas nfe_download_reports, nfe_download_files) – deixar para versão futura.
- CT-e.
- Alteração do aplicativo DocDelivery ou do script run.py além do necessário para extrair núcleo reutilizável pela API.
- Upload de certificado ou cadastro de empresas apenas pela API (frontend pode usar Supabase direto).

---

## 13. Entregáveis e fases sugeridas

**Fase 1 – API**

- Extrair núcleo de download do script NFSe (função reutilizável: config_id → download → gravar reports/files no Supabase).
- Implementar FastAPI: POST /api/nfse/download (job em background), GET /api/nfse/jobs/{job_id}, GET /api/nfse/configs, GET /api/nfse/reports, GET /api/nfse/reports/{report_id}, GET /health.
- Autenticação JWT (Supabase) e validação de permissão por org.
- README e /docs (OpenAPI).

**Fase 2 – Frontend mínimo**

- Projeto frontend (React/Vue/Next) com login Supabase; seleção de org (se aplicável).
- Telas: Configurações (listar, criar, editar, excluir NFS-e); Execução (select config, Iniciar, status e resultado); Relatórios (listar, filtrar, expandir arquivos, download).
- Integração com a API para execução; Supabase direto para configs e relatórios.

**Fase 3 – Polish e integração**

- Download em lote de arquivos; totais por competência; melhorias de UX.
- Documentação de deploy (API + frontend); opcionalmente API Key para integradores.

---

## 14. Referências

- **DocDelivery – módulo Download DFe:** `src/pages/app/DownloadDfe.tsx`, `src/components/app/DfeConfigSection.tsx`.
- **Script NFSe (Python):** `scripts/nfse-python/run.py`, `nfse/downloader.py`, `storage.py`, `reports.py`, `xml_parser.py`.
- **Supabase:** migrations `20260215000000_company_dfe_config_nfse_download.sql`, `20260216000000_nfe_download_reports.sql` (apenas NFS-e usado nesta versão).
- **Documentação:** `docs/NFSE_DOWNLOAD.md`.

---

## 15. Orientações detalhadas para criação do projeto (uso no chat em novo repositório)

Esta seção fornece o passo a passo e os detalhes necessários para criar o novo aplicativo em um **repositório separado**, usando o chat (Cursor/IA) no contexto do novo projeto. Use este PRD como documento de referência no novo repositório.

### 15.1 Premissas e onde começar

- **Repositório:** Criar um repositório novo (ex.: `nfse-api-web` ou `docdelivery-nfse-app`). O app é independente do DocDelivery.
- **Supabase:** Usar o **mesmo projeto** do DocDelivery. Não criar novas tabelas; usar as existentes: `company_dfe_config`, `nfse_download_reports`, `nfse_download_files`, `companies`, `organizations`, `memberships` e o bucket `document-delivery`.
- **Ordem recomendada:** Implementar a **API primeiro** (com núcleo de download reutilizado), depois o **frontend** que consome a API e o Supabase.
- **Prompt sugerido para o chat no novo projeto:** *"Crie este projeto conforme o PRD que anexei. Comece pela API FastAPI (seção 15.2 e 15.3 do PRD)."*

---

### 15.2 Estrutura do projeto da API (backend)

**Estrutura de pastas sugerida** (na raiz do novo repo ou em pasta `api/`):

```
api/
  main.py              # ou api.py – app FastAPI, registro de rotas, middleware
  requirements.txt
  .env.example
  routes/
    nfse.py            # endpoints: download, jobs, configs, reports
  core/                 # ou services/
    nfse_runner.py     # núcleo de download (adaptado do script NFSe)
    auth.py            # validação JWT Supabase (e opcionalmente API Key)
  (opcional) models/
  (opcional) config.py # carregar env
```

**Arquivo `requirements.txt` da API (exemplo):**

```
fastapi>=0.109.0
uvicorn[standard]>=0.27.0
supabase>=2.0.0
requests>=2.28.0
cryptography>=41.0.0
python-dotenv>=1.0.0
# para JWT: PyJWT e jose ou usar supabase para get_user
```

---

### 15.3 Reutilizar o script NFSe do DocDelivery

O código de download está no repositório **DocDelivery**, em `scripts/nfse-python/`.

**Arquivos a copiar ou adaptar para o novo app:**

- **Lógica de download:** `nfse/downloader.py` (classe `NFSeDownloader`, método `run_supabase`), `nfse/config.py` (dataclass `Config`).
- **Upload e relatórios:** `storage.py` (upload para bucket), `reports.py` (`create_report`, `update_last_nsu`), `xml_parser.py` (`parse_nfse_xml`).
- **Senha do certificado:** mesma lógica de `run.py` – env `DFE_CERT_PASS_PLAIN` (JSON por `company_id`) ou campo `cert_pass_encrypted` da config no Supabase.

**O que implementar no novo app:**

- Uma **função única** no backend, por exemplo:
  - `run_nfse_download(supabase, config_id: str, write_callback, running_callback) -> dict`
- Essa função deve:
  1. Buscar a configuração em `company_dfe_config` (com join em `companies`: id, cnpj, name, org_id).
  2. Baixar o certificado do bucket `document-delivery` pelo `cert_storage_path`.
  3. Resolver a senha: `DFE_CERT_PASS_PLAIN` (env) por `company_id` ou `cert_pass_encrypted` da linha.
  4. Montar callbacks: `get_last_nsu`, `save_last_nsu`, `on_file` (para cada XML: parse, upload no bucket, append em lista `uploaded`).
  5. Instanciar o downloader (equivalente a `NFSeDownloader(Config())`) e chamar `run_supabase(pfx_bytes, pfx_password, cnpj, get_last_nsu, save_last_nsu, on_file, delay_seconds, timeout, download_pdf, write, running)`.
  6. Ao final (sucesso ou exceção), chamar `create_report(...)` com a lista `uploaded` e status.
  7. Retornar um dicionário: `report_id`, `total_files`, `status` ("sucesso" | "erro"), `error_message` (opcional), `started_at`, `finished_at`.

**Path do certificado no bucket:** manter convenção do app atual, ex.: `dfe/certs/{company_id}/certificado.pfx`.

---

### 15.4 Endpoints da API (especificação para implementação)

| Método | Caminho | Body (se aplicável) | Resposta | Observação |
|--------|---------|---------------------|----------|------------|
| GET | `/health` ou `/api/health` | — | 200 `{"status":"ok"}` | Sem autenticação. |
| POST | `/api/nfse/download` | `{"config_id": "uuid"}` | 202 `{"job_id": "uuid", "status": "pending"}` | Validar JWT (e permissão org). Disparar job em background. |
| GET | `/api/nfse/jobs/{job_id}` | — | 200 `{"status": "pending"\|"running"\|"success"\|"error", "report_id"?, "total_files"?, "error_message"?, "started_at", "finished_at"}` | Exige auth. |
| GET | `/api/nfse/configs` | — | 200 lista de configs (id, company_id, companies(name, cnpj), last_nsu, delay_seconds, timeout, is_active) | Exige auth; filtrar por org do usuário. |
| GET | `/api/nfse/reports` | Query: `org_id`, `company_id?`, `competencia?` (YYYY-MM), `limit?`, `offset?` | 200 lista de nfse_download_reports (com companies(name)) | Exige auth; RLS lógico na API. |
| GET | `/api/nfse/reports/{report_id}` | — | 200 relatório + lista de nfse_download_files | Exige auth; verificar org. |

**Autenticação nos endpoints (exceto health):**

- Aceitar header `Authorization: Bearer <jwt>` (JWT do Supabase).
- Validar assinatura do JWT com o JWT secret do projeto Supabase (Dashboard → Settings → API → JWT Secret).
- Extrair `sub` (user_id). Para cada `config_id` ou `report_id`, verificar se o usuário pertence à org da empresa/relatório: consultar `memberships` (user_id, org_id) e cruzar com `companies.org_id` ou `nfse_download_reports.org_id`. Retornar 403 se não autorizado.
- Opcional: aceitar header `X-API-Key` com valor igual a variável de ambiente `API_KEY`; nesse caso considerar autorizado (ou restringir por config_id conforme política).

---

### 15.5 Jobs em background

- Ao receber `POST /api/nfse/download`, gerar um `job_id` (UUID), registrar o job em um armazenamento em memória (ex.: dict global `jobs: dict[job_id, {status, report_id, total_files, error_message, started_at, finished_at}]`) ou em tabela/Redis.
- Inicialmente: `status = "pending"`; ao iniciar a execução, `status = "running"`.
- Executar `run_nfse_download(...)` em uma **thread** (ex.: `threading.Thread`) ou `asyncio.to_thread`, passando um callback `write` que pode logar (e opcionalmente atualizar algo) e `running=lambda: True` (ou um flag cancelável).
- Ao terminar (sucesso ou exceção), atualizar o job: `status = "success"` ou `"error"`, `report_id`, `total_files`, `error_message`, `finished_at`.
- `GET /api/nfse/jobs/{job_id}` apenas lê o estado atual do job e retorna JSON.

**Opcional:** Limitar 1 job com status `running` por `config_id`; se já existir, retornar 409 Conflict ou enfileirar.

---

### 15.6 Variáveis de ambiente da API

| Variável | Obrigatório | Descrição |
|----------|-------------|-----------|
| `SUPABASE_URL` | Sim | URL do projeto Supabase (mesmo do DocDelivery). |
| `SUPABASE_SERVICE_ROLE_KEY` | Sim | Service role key (backend); não expor no frontend. |
| `DFE_CERT_PASS_PLAIN` | Não* | JSON: `{"<company_id_uuid>": "senha_do_certificado"}`. *Se não houver, usar `cert_pass_encrypted` da linha em `company_dfe_config`. |
| `API_KEY` | Não | Se definida, aceitar header X-API-Key para integradores. |
| `JWT_SECRET` ou uso da URL do Supabase | Sim (para JWT) | Para validar JWT do Supabase (JWT Secret do projeto). Algumas libs usam `SUPABASE_URL` + endpoint para obter o JWKS. |

Criar `.env.example` no repositório da API com as chaves sem valores sensíveis.

---

### 15.7 Estrutura do projeto do frontend

**Estrutura de pastas sugerida** (na raiz do novo repo ou em pasta `web/`):

```
web/
  src/
    main.tsx (ou main.ts)
    App.tsx
    routes/ ou pages/
      Login.tsx
      Dashboard.tsx (layout com menu)
      Configuracoes.tsx    # listar, criar, editar, excluir configs NFS-e
      Execucao.tsx         # select config, botão Iniciar, status e resultado
      Relatorios.tsx       # listar reports, filtrar, expandir arquivos, download
    components/
      # componentes reutilizáveis (tabelas, formulários, etc.)
    lib/
      supabase.ts          # cliente Supabase (VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY)
      api.ts               # cliente HTTP para a API (base URL + Bearer token)
    contexts/
      Auth.tsx             # sessão Supabase
      Org.tsx              # org selecionada (se multi-org)
  index.html
  package.json
  .env.example
```

**Dependências frontend (exemplo):**

- `@supabase/supabase-js` (auth, tabelas, storage).
- React + React Router (ou Vue Router / Next.js).
- `axios` ou `fetch` para chamadas à API; enviar sempre `Authorization: Bearer ${session.access_token}`.
- UI: à escolha (Tailwind, shadcn/ui, Material UI, etc.).

---

### 15.8 Telas do frontend (detalhamento para implementação)

- **Login:** Página com e-mail e senha (e opcional “Esqueci a senha” / magic link). Usar `supabase.auth.signInWithPassword` (ou `signInWithOtp`). Após sucesso, redirecionar para layout principal (ex.: `/configuracoes` ou `/execucao`). Botão de logout que chama `supabase.auth.signOut()`.
- **Seleção de organização (se multi-org):** Dropdown ou contexto que lista orgs do usuário (tabela `memberships` + `organizations`), armazena a org ativa e usa em todas as listagens (configs, reports).
- **Configurações:**
  - Tabela: colunas empresa (nome), tipo (NFS-e), last_nsu, ativo (sim/não), delay_seconds, timeout, ações (Editar, Excluir). Dados de `company_dfe_config` com `companies(name, cnpj)`, filtrado por org. Botão “Nova configuração”.
  - Formulário criar/editar: select de empresa (lista de `companies` da org), tipo DFe fixo “NFS-e”, upload de arquivo .pfx, campo senha do certificado (ou aviso de usar env no backend), last_nsu (número), download_pdf (checkbox), delay_seconds, timeout, is_active. Salvar: upload do arquivo para `document-delivery` em path `dfe/certs/{company_id}/certificado.pfx`; insert ou update em `company_dfe_config` com `cert_storage_path` e demais campos. Excluir: confirmação; delete em `company_dfe_config` (e opcionalmente remover arquivo do storage).
- **Execução:**
  - Select com as configurações NFS-e ativas (da org). Fonte: Supabase `company_dfe_config` (dfe_type='nfse', is_active=true) ou GET /api/nfse/configs.
  - Botão “Iniciar download”. Ao clicar: POST /api/nfse/download com body `{ config_id: selectedConfigId }` e header `Authorization: Bearer ${session.access_token}`. Receber 202 e `job_id`.
  - Exibir “Download em andamento…” e fazer polling em GET /api/nfse/jobs/{job_id} a cada 2–5 segundos até `status` ser `success` ou `error`. Exibir então: “Concluído. X arquivo(s). Relatório: [link]” ou “Erro: {error_message}”.
- **Relatórios:**
  - Filtros: empresa (select de companies da org), competência (mês/ano, ex.: select “2024-01”, “2024-02”, “Todas”).
  - Tabela: empresa (nome), período (period_start – period_end), total de arquivos, valor total, status, data/hora (started_at). Ordenação por started_at decrescente. Dados de `nfse_download_reports` com `companies(name)`.
  - Ao expandir linha (ou abrir detalhe): carregar `nfse_download_files` daquele report_id. Colunas: número (nfse_number), emissão (emission_date), valor, NSU, ação “Baixar”. Botão “Baixar” chama `supabase.storage.from('document-delivery').createSignedUrl(file.storage_path, 300)` e abre o link ou inicia download.
  - Desejável: checkbox em cada arquivo e botão “Baixar selecionados” (múltiplas signed URLs em sequência). Totais gerais (e por competência quando filtro ativo) no topo.

---

### 15.9 Variáveis de ambiente do frontend

| Variável | Descrição |
|----------|-----------|
| `VITE_SUPABASE_URL` | URL do projeto Supabase (mesmo do DocDelivery). |
| `VITE_SUPABASE_ANON_KEY` | Chave anon/public do Supabase. |
| `VITE_API_URL` | URL base da API (ex.: `https://api.seudominio.com` ou `http://localhost:8000`). |

Criar `.env.example` no frontend com essas chaves.

---

### 15.10 Ordem prática de implementação (checklist)

1. **Criar repositório** e README com nome do projeto, objetivo e referência a este PRD (cópia ou link).
2. **API – esqueleto:** Projeto Python com FastAPI, `GET /health`, carregar `.env`, `requirements.txt`.
3. **API – autenticação:** Middleware ou dependency que valida JWT (Bearer); extrair user_id; função auxiliar que, dado user_id e config_id (ou report_id), verifica se o usuário pertence à org (memberships + companies/reports). Retornar 401/403 quando inválido.
4. **API – núcleo de download:** Copiar/adaptar do DocDelivery (scripts/nfse-python) a lógica para `run_nfse_download(supabase, config_id, ...)` e testar em script local ou endpoint temporário (POST sync).
5. **API – jobs:** POST /api/nfse/download (registra job, inicia thread com run_nfse_download, retorna 202). GET /api/nfse/jobs/{job_id}. Armazenamento em memória (dict) para estado dos jobs.
6. **API – listagens:** GET /api/nfse/configs e GET /api/nfse/reports (e GET /api/nfse/reports/{id}) com filtros e checagem de org.
7. **Testar API:** Swagger em /docs; Postman ou curl com JWT obtido após login no frontend ou via Supabase Auth (getSession).
8. **Frontend – projeto:** Criar app (Vite+React, Vue ou Next), configurar Supabase client e variáveis de ambiente.
9. **Frontend – login:** Página de login e rota protegida; contexto de sessão (Supabase Auth).
10. **Frontend – Configurações:** Listar configs (Supabase), formulário criar/editar/excluir (upload cert, company_dfe_config).
11. **Frontend – Relatórios:** Listar nfse_download_reports com filtros; expandir e listar nfse_download_files; download via signed URL.
12. **Frontend – Execução:** Select de config, botão Iniciar, chamada à API, polling de job, exibição de resultado.
13. **Ajustes:** Download em lote (relatórios), totais por competência, responsividade, README de deploy.

---

### 15.11 Referência rápida para o chat no novo projeto

Ao abrir o chat no **novo repositório**, você pode anexar ou colar trechos deste PRD e usar prompts como:

- *"Configure o projeto da API conforme a seção 15.2 e 15.4 do PRD: FastAPI, /health, estrutura de pastas e endpoints listados."*
- *"Implemente a função run_nfse_download conforme a seção 15.3: buscar config, baixar cert, callbacks, downloader run_supabase, create_report. Use a mesma lógica do DocDelivery em scripts/nfse-python."*
- *"Adicione autenticação JWT do Supabase nos endpoints conforme seção 15.4 e 15.9; valide permissão por org para config_id e report_id."*
- *"Crie a tela de Execução do frontend conforme seção 15.8: select de config, POST /api/nfse/download, polling GET /jobs/{id}, exibir resultado."*

**Caminhos no repositório DocDelivery (para copiar/consultar):**

- Módulo Download DFe (telas e fluxos): `src/pages/app/DownloadDfe.tsx`, `src/components/app/DfeConfigSection.tsx`
- Script NFSe (download, storage, reports): `scripts/nfse-python/run.py`, `nfse/downloader.py`, `nfse/config.py`, `storage.py`, `reports.py`, `xml_parser.py`
- Migrations (tabelas e RLS): `supabase/migrations/20260215000000_company_dfe_config_nfse_download.sql`

---

*Este PRD orienta a construção do novo aplicativo em repositório separado, com API (FastAPI) e frontend web plugados ao mesmo Supabase do DocDelivery, gerenciando configurações, execuções e relatórios de NFS-e conforme o módulo Download DFe do app atual. Use a seção 15 para executar a criação do projeto passo a passo, inclusive via chat em um novo projeto.*
