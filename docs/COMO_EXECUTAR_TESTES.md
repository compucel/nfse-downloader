# Como executar os testes automatizados (relatório Buffon)

## Pré-requisitos

1. **API rodando**  
   Em um terminal: `uvicorn api.main:app --port 8000` (ou a URL que estiver em `API_BASE`).

2. **Variáveis em `api/.env`**
   - `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` (obrigatórios para buscar empresa Buffon e, se usar login, para auth).
   - `API_BASE` (opcional) – default `http://localhost:8000`.

3. **Autenticação (JWT)** – o endpoint GET /api/nfse/reports exige JWT (não aceita só API_KEY). Use uma das opções:

   - **Opção A – Token fixo**  
     No `.env`:  
     `TEST_JWT=<seu_token_jwt>`  
     (Obtenha o token fazendo login no frontend e em DevTools → Application → ver o token da sessão Supabase, ou use Supabase Dashboard para gerar um token de teste.)

   - **Opção B – Login por e-mail/senha**  
     No `.env`:  
     `TEST_USER_EMAIL=...`  
     `TEST_USER_PASSWORD=...`  
     E um dos: `SUPABASE_ANON_KEY` ou `SUPABASE_SERVICE_ROLE_KEY`  
     (O teste chama `sign_in_with_password` para obter o JWT.)

O usuário (token ou email/senha) deve ter acesso à organização em que está a empresa **Buffon** (membership na org que contém a company “Buffon”).

## Executar os testes

Na raiz do projeto:

```bash
cd api
pip install -r requirements.txt
python -m pytest tests/test_reports_buffon.py -v
```

Ou, a partir da raiz:

```bash
pip install -r requirements.txt
pytest api/tests/test_reports_buffon.py -v
```

## O que os testes fazem

1. **test_reports_require_auth** – Chama GET /api/nfse/reports sem Authorization; espera **403**. (Se a API não estiver rodando, o teste é ignorado.)

2. **test_reports_structure** – Com JWT, chama GET /api/nfse/reports e verifica que a resposta tem `reports` (lista) e `summary` com `total_files` e `total_value`.

3. **test_reports_buffon_filter** – Com JWT, resolve o `company_id` da empresa cujo nome contém “Buffon” (Supabase), chama GET /api/nfse/reports?company_id=<buffon> e valida a estrutura (relatório da execução da Buffon).

4. **test_report_detail_buffon** – Se existir pelo menos um relatório para a Buffon, chama GET /api/nfse/reports/{id} e verifica que o detalhe contém a lista `files`.

Se não houver empresa “Buffon” no Supabase ou não houver relatórios, alguns testes podem ser **pulados** (pytest skip).
