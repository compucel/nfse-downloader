# Teste de execução – Download NFS-e

Orientações para validar o fluxo de download (API, frontend e Supabase/bucket) após a integração do runner real.

## Pré-requisitos

- **Supabase:** mesmo projeto do DocDelivery; tabelas `company_dfe_config`, `nfse_download_reports`, `nfse_download_files`, `companies`; bucket `document-delivery`.
- **Config de teste:** uma linha em `company_dfe_config` com:
  - `dfe_type = 'nfse'`
  - `company_id` válido (empresa com `org_id`)
  - `cert_storage_path` apontando para um .pfx no bucket (ex.: `dfe/certs/{company_id}/certificado.pfx`)
  - `is_active = true`
- **Certificado:** arquivo .pfx no path acima; senha em `DFE_CERT_PASS_PLAIN` (env) ou em `cert_pass_encrypted` na config.
- **API:** variáveis `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `JWT_SECRET` (e opcionalmente `DFE_CERT_PASS_PLAIN`) configuradas; API no ar: `uvicorn api.main:app --reload --port 8000`.

## 1. Teste via API (curl / Postman / Swagger)

1. **Obter JWT:** login no frontend (Supabase Auth) e copiar o token da sessão (DevTools → Application ou `supabase.auth.getSession()`), ou usar Supabase para obter sessão de um usuário de teste.
2. **Disparar download:**
   - `POST /api/nfse/download`
   - Headers: `Authorization: Bearer <jwt>`, `Content-Type: application/json`
   - Body: `{"config_id": "<uuid_da_config_de_teste>"}`
   - Esperado: **202** e corpo com `job_id` e `status: "pending"`.
3. **Acompanhar job:**
   - `GET /api/nfse/jobs/<job_id>`
   - Headers: `Authorization: Bearer <jwt>`
   - Repetir a cada 2–5 s até `status` ser `success` ou `error`.
4. **Validar resultado:**
   - Se `success`: verificar `report_id`, `total_files`; abrir `GET /api/nfse/reports/<report_id>` e conferir lista de arquivos.
   - No Supabase: linha em `nfse_download_reports` com esse `report_id`; linhas em `nfse_download_files` com os `storage_path` e dados esperados.
   - No bucket `document-delivery`: existência dos arquivos nos paths retornados.

## 2. Teste via frontend

1. Fazer login na aplicação (Supabase).
2. Aba **Execução:** escolher a configuração de teste no select, clicar em **Iniciar download**.
3. Aguardar o polling até **Concluído** ou **Erro**.
4. Se sucesso: abrir **Ver relatório** e na tela de Relatórios conferir o relatório e o download de um XML (signed URL).

## 3. Teste direto do runner (opcional)

Script local para depurar sem passar pela API:

```python
from supabase import create_client
from api.config import SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY
from api.core.nfse_runner import run_nfse_download

supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)
config_id = "uuid-da-config-de-teste"
result = run_nfse_download(supabase, config_id, write_callback=lambda msg: print(msg))
print(result)  # report_id, total_files, status, error_message, ...
```

## 4. Casos a validar

- **Sucesso:** relatório criado, `total_files` > 0 quando houver XMLs no Portal para o NSU/período; arquivos no bucket; `last_nsu` atualizado na config.
- **Erro de certificado/senha:** relatório com status `error` e mensagem objetiva (sem expor senha).
- **Nenhum documento novo:** relatório com `total_files = 0`, status `success`.
- **409:** dois POSTs de download para a mesma config sem esperar o primeiro terminar; o segundo deve retornar 409 Conflict.
