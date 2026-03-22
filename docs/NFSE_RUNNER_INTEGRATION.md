# Integração do núcleo de download NFS-e (Portal Nacional)

O módulo [api/core/nfse_runner.py](../api/core/nfse_runner.py) expõe a função `run_nfse_download(supabase, config_id, write_callback, running_callback)` e já utiliza o downloader real em [api/core/nfse/](../api/core/nfse/) (NFSeDownloader, upload para bucket, parse XML). O runner chama `_run_downloader_real`, que instancia `NFSeDownloader(Config(...))`, executa `run_supabase` e, para cada XML, faz upload via `upload_nfse_file`, parse via `parse_nfse_xml`, e persiste o relatório. Para **teste de execução**, use [TESTE_EXECUCAO.md](TESTE_EXECUCAO.md).

## Referência no DocDelivery

- **Pasta:** `scripts/nfse-python/`
- **Arquivos relevantes:**  
  - `nfse/downloader.py` – classe `NFSeDownloader`, método `run_supabase`  
  - `nfse/config.py` – dataclass `Config`  
  - `storage.py` – upload para o bucket  
  - `reports.py` – `create_report`, `update_last_nsu`  
  - `xml_parser.py` – `parse_nfse_xml`  
  - `run.py` – uso da senha do certificado (env `DFE_CERT_PASS_PLAIN` ou `cert_pass_encrypted`)

## O que o runner já faz (não precisa duplicar)

- Carrega a configuração em `company_dfe_config` (com join em `companies`).
- Baixa o certificado do bucket `document-delivery` por `cert_storage_path`.
- Resolve a senha: `DFE_CERT_PASS_PLAIN` (env) por `company_id` ou `cert_pass_encrypted` na config.
- Chama o downloader (stub ou real) com callbacks `get_last_nsu`, `save_last_nsu`, `on_file`.
- Cria o relatório em `nfse_download_reports` e `nfse_download_files` e atualiza `last_nsu` na config.

## Passos para integrar o downloader real

1. Copiar ou adaptar para este repositório os módulos do DocDelivery listados acima (por exemplo em `api/core/nfse/` ou ao lado de `nfse_runner.py`).
2. Em `api/core/nfse_runner.py`, substituir o corpo de `_run_downloader_stub` por uma chamada equivalente a:
   - Instanciar `NFSeDownloader(Config(...))` (ou o equivalente adaptado).
   - Chamar `run_supabase(pfx_bytes, pfx_password, cnpj, get_last_nsu, save_last_nsu, on_file, delay_seconds, timeout, download_pdf, write, running)`.
3. Garantir que o callback `on_file` receba dicionários no formato esperado por `_create_report`: `file_type`, `storage_path`, `nfse_number`, `emission_date`, `value`, `nsu`.
4. Manter o path do certificado no bucket: `dfe/certs/{company_id}/certificado.pfx` (ou a convenção já usada no DocDelivery).
5. Testar com uma config ativa e certificado válido; conferir criação de relatório e arquivos no Supabase e arquivos no bucket.

## Variáveis de ambiente

- `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` – já usadas pelo runner.
- `DFE_CERT_PASS_PLAIN` – JSON `{"<company_id_uuid>": "senha"}`; opcional se a config tiver `cert_pass_encrypted`.

## PRD

Detalhes da interface e do fluxo estão na seção **15.3** do [PRD-Novo-App-NFSe-API-Web.md](../PRD-Novo-App-NFSe-API-Web.md).
