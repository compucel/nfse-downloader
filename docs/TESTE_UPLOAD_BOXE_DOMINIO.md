# Teste de upload NFS-e para BOX-e (API Domínio)

Este documento descreve como executar o teste individual de upload de uma NFS-e para a API Domínio (Thomson Reuters), com armazenamento no módulo BOX-e.

## Pré-requisitos

- Config NFS-e ativa no app (Supabase: `company_dfe_config`).
- Pelo menos um relatório com arquivos XML baixados (`nfse_download_files`, bucket `document-delivery`).
- Credenciais Domínio: Client ID, Client Secret e x-integration-key (contador) ou integrationKey já gerada.
- Confirmação de que o módulo BOX-e está ativo para o cliente no Domínio.

## Antes do teste — obter credenciais

Conforme o relatório da API Domínio (seção "Como Iniciar a Integração"):

1. **Solicitação de credenciais:** Enviar e-mail para **api.dominio@tr.com** informando o nome e o e-mail do sistema ERP. O prazo de resposta é de até 1 dia útil, com o fornecimento das chaves **Client ID** e **Client Secret**.
2. **Homologação:** Solicitar ambiente de homologação fornecendo um CNPJ de exemplo para testes. Validar todo o fluxo de integração nesse ambiente antes de ir para produção.
3. **Produção:** Após validação completa em homologação, ativar a integração em produção com as credenciais definitivas.

A **x-integration-key** (chave do contador) ou a **integrationKey** já gerada é obtida pelo escritório de contabilidade do cliente. A confirmação de que o módulo BOX-e está ativo deve ser verificada com o Escritório Domínio ou no contrato.

## Passo 1: Obter dados necessários e listar arquivos

Use a rota de setup para escolher a configuração e o arquivo do teste:

```http
GET /api/nfse/boxe-test-setup?config_id={uuid}
Authorization: Bearer {JWT}
```

A resposta inclui:

- **config**: dados da config e da empresa (nome, CNPJ, company_id).
- **required_data**: checklist dos dados necessários para executar o teste.
- **files**: lista de arquivos XML da configuração (id, storage_path, nfse_number, emission_date, value, nsu, …).

Anote o `storage_path` do arquivo que deseja enviar no teste.

### Via interface web

Na aplicação frontend, acesse **Teste BOX-e** no menu. Procedimento:

1. **Selecionar configuração** — Escolha uma configuração (lista das configs NFS-e da sua organização). A tela exibe os dados do cliente e a lista de arquivos XML da configuração.
2. **Informar dados necessários** — Preencha os campos do formulário "Dados necessários":
   - **Client ID OAuth** — obtido da Domínio/Thomson (api.dominio@tr.com).
   - **Client Secret OAuth** — idem.
   - **Chave do contador (x-integration-key)** — fornecida pelo escritório de contabilidade do cliente; ou **integrationKey já gerada**, se você já tiver ativado a integração para esse cliente.
   - **Módulo BOX-e ativo** — marque o checkbox para confirmar que o BOX-e está ativo para o cliente (Escritório Domínio / contrato).
3. **Validar conexões** — Antes do envio, use os botões de validação:
   - **Validar conexão OAuth** — testa Client ID e Client Secret (obtenção do token). Preencha os dois campos e clique no botão; a mensagem de sucesso ou erro aparece abaixo.
   - **Validar chave do contador** — testa a x-integration-key junto com OAuth (chamada activation/info). Preencha Client ID, Client Secret e chave do contador e clique no botão; em caso de sucesso são exibidos os dados do escritório/cliente retornados pela API.
4. **Selecionar arquivo** — Na tabela de arquivos da configuração, escolha **um arquivo** (clique na linha ou no radio).
5. **Executar teste de upload** — Clique em **Executar teste de upload** para enviar o XML para a API Domínio (BOX-e). O servidor usa as credenciais informadas no formulário ou, se estiverem vazias, as variáveis de ambiente do `.env` da API (veja Passo 2).

O teste é executado no servidor via `POST /api/nfse/boxe-test-upload`; o body pode incluir opcionalmente `client_id`, `client_secret`, `integration_key` ou `x_integration_key` quando preenchidos na interface.

## Passo 2: Variáveis de ambiente

No `api/.env` (ou `.env` na raiz), configure:

```env
SUPABASE_URL=https://...
SUPABASE_SERVICE_ROLE_KEY=...

DOMINIO_CLIENT_ID=...
DOMINIO_CLIENT_SECRET=...
DOMINIO_INTEGRATION_KEY=...
```

Ou, em vez de `DOMINIO_INTEGRATION_KEY`, use a chave do contador para obter a integration key no próprio script:

```env
DOMINIO_X_INTEGRATION_KEY=...
```

O script chama `activation/enable` e usa a `integrationKey` retornada.

## Passo 3: Executar o script de upload

Na raiz do projeto, com dependências instaladas (`pip install -r api/requirements.txt`):

```bash
python scripts/upload_nfse_to_dominio_boxe.py --storage-path "org_id/company_id/nfse/2024/01/NFS-e_2024-01_12345678....xml"
```

Use exatamente o `storage_path` retornado em `files[].storage_path` na rota de setup.

Opções:

- `--no-boxe`: envia com `boxeFile: false`.
- `--check-status`: após o envio, consulta o status do lote em `GET /dominio/invoice/v3/batches/{id}`.

Exemplo com consulta de status:

```bash
python scripts/upload_nfse_to_dominio_boxe.py --storage-path "..." --check-status
```

## Resultado esperado

- **POST /batches**: resposta com ID do lote e mensagem de aguardando processamento.
- **GET /batches/{id}** (se usar `--check-status`): mensagem de sucesso, por exemplo *"Arquivo armazenado na API"*.

## Referências

- [API Domínio Sistemas — Relatório de URLs, Endpoints e Possibilidades de Integração](API%20Domínio%20Sistemas%20(Thomson%20Reuters)%20—%20Relatório%20de%20URLs,%20Endpoints%20e%20Possibilidades%20de%20Integração.md)
- Rota de setup: `GET /api/nfse/boxe-test-setup`
- Rota de execução do teste: `POST /api/nfse/boxe-test-upload` (body: `config_id`, `storage_path`, `check_status`, `boxe`)
- Interface web: menu **Teste BOX-e** (rota `/teste-boxe`)
- Script: `scripts/upload_nfse_to_dominio_boxe.py`
