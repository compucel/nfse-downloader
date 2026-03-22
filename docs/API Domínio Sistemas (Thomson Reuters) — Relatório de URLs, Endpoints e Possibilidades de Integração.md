# API Domínio Sistemas (Thomson Reuters) — Relatório de URLs, Endpoints e Possibilidades de Integração

> **Fonte primária analisada:** Conversa técnica compartilhada pelo usuário, complementada por acesso direto à documentação oficial da Domínio Sistemas e ao Developer Portal da Thomson Reuters.

---

## 1. Visão Geral

A **API do Domínio Sistemas**, comercializada pela Thomson Reuters sob a marca **Onvio BR Accounting API**, é uma interface de integração voltada para **ERPs externos** que precisam enviar documentos fiscais eletrônicos de forma automática e online para o sistema contábil Domínio. O objetivo central é eliminar o processo manual de envio de XMLs pelos clientes, automatizando a entrega de notas fiscais diretamente ao escritório de contabilidade.

O **BOX-e** é um módulo adicional contratável que complementa essa integração, oferecendo armazenamento em nuvem dos arquivos XML pelo prazo legal de 5 anos. Enquanto a API cuida do transporte e recepção dos documentos, o BOX-e é responsável pelo arquivamento seguro e pela disponibilidade dos arquivos para consulta e importação posterior.

A API não é pública nem de acesso livre. O acesso é restrito a parceiros e integradores cadastrados, que recebem credenciais exclusivas após solicitação formal via e-mail.

---

## 2. URLs Identificadas

A tabela abaixo consolida todas as URLs relevantes identificadas na análise do conteúdo e na pesquisa complementar:

| Categoria | URL | Descrição |
|-----------|-----|-----------|
| **Autenticação** | `https://auth.thomsonreuters.com/oauth/token` | Endpoint de geração de Token OAuth 2.0 |
| **API Principal** | `https://api.onvio.com.br` | Base URL de todos os endpoints da API Domínio |
| **Verificação de Cliente** | `https://api.onvio.com.br/dominio/integration/v1/activation/info` | Confirmação de dados do cliente pelo contador |
| **Ativação de Integração** | `https://api.onvio.com.br/dominio/integration/v1/activation/enable` | Geração da chave de integração (Integration Key) |
| **Envio de XML** | `https://api.onvio.com.br/dominio/invoice/v3/batches` | Envio de documentos fiscais em XML |
| **Consulta de Status** | `https://api.onvio.com.br/dominio/invoice/v3/batches/{id}` | Verificação do status de processamento do envio |
| **Documentação Oficial** | `https://suporte.dominioatendimento.com/central/faces/solucao.html?codigo=8476` | Documentação de integração API para ERPs |
| **Importação BOX-e** | `https://suporte.dominioatendimento.com/central/faces/solucao.html?codigo=8931` | Como importar notas BOX-e no Sistema Domínio |
| **Página de Integração ERP** | `https://www.dominiosistemas.com.br/solucoes/integracao-com-erp/` | Página comercial de integração com ERPs |
| **Módulo BOX-e** | `https://www.dominiosistemas.com.br/solucoes/modulo-box-e/` | Página do módulo adicional BOX-e |
| **Central do Desenvolvedor** | `https://www.dominiosistemas.com.br/lp-centraldodesenvolvedor-api/` | Recursos técnicos, exemplos de código e Postman collection |
| **Developer Portal** | `https://developerportal.thomsonreuters.com/onvio-br-accounting-api` | Portal oficial de desenvolvedores da Thomson Reuters |
| **Documentação API (Portal)** | `https://developerportal.thomsonreuters.com/onvio-br-accounting-api/documents/documentao-api` | Documentação técnica de leiautes e formatos aceitos |

---

## 3. Endpoints da API — Especificações Técnicas

### 3.1 Geração de Token de Acesso

O primeiro passo de qualquer integração é a obtenção de um **Access Token** via OAuth 2.0, que autoriza todas as operações subsequentes.

| Atributo | Valor |
|----------|-------|
| **Método** | `POST` |
| **URL** | `https://auth.thomsonreuters.com/oauth/token` |
| **Autenticação** | Basic Auth (Client ID + Client Secret) |
| **Content-Type** | `application/x-www-form-urlencoded` |
| **Validade do Token** | 24 horas |
| **Limite de Requisições** | Máximo 40/dia (bloqueio acima disso) |

**Parâmetros obrigatórios no Body:**

| Parâmetro | Valor |
|-----------|-------|
| `grant_type` | `client_credentials` |
| `client_id` | Fornecido pela Domínio Sistemas |
| `client_secret` | Fornecido pela Domínio Sistemas |
| `audience` | `409f91f6-dc17-44c8-a5d8-e0a1bafd8b67` |

> **Importante:** O token gerado é único por ERP e deve ser compartilhado entre todos os clientes daquele sistema. Não se deve gerar um token por cliente — apenas um token diário para todo o ERP.

---

### 3.2 Confirmação da Chave do Cliente

Antes de gerar a Integration Key, é necessário validar se a chave fornecida pelo contador pertence realmente ao cliente esperado.

| Atributo | Valor |
|----------|-------|
| **Método** | `GET` |
| **URL** | `https://api.onvio.com.br/dominio/integration/v1/activation/info` |
| **Header: Authorization** | `Bearer {access_token}` |
| **Header: x-integration-key** | Chave fornecida pelo contador |

**Retorno:** Nome do Escritório de Contabilidade, Nome do Cliente e CNPJ do Cliente.

---

### 3.3 Geração da Integration Key

Com a chave do cliente confirmada, o próximo passo é gerar a **Integration Key**, que será utilizada em todos os envios de documentos fiscais para aquele cliente específico.

| Atributo | Valor |
|----------|-------|
| **Método** | `POST` |
| **URL** | `https://api.onvio.com.br/dominio/integration/v1/activation/enable` |
| **Header: Authorization** | `Bearer {access_token}` |
| **Header: x-integration-key** | Chave fornecida pelo contador |

**Retorno:** `integrationKey` — chave exclusiva e permanente para aquele cliente.

---

### 3.4 Envio de Documentos Fiscais (XML)

Este é o endpoint central da integração, responsável pelo envio efetivo dos documentos fiscais.

| Atributo | Valor |
|----------|-------|
| **Método** | `POST` |
| **URL** | `https://api.onvio.com.br/dominio/invoice/v3/batches` |
| **Header: Authorization** | `Bearer {access_token}` |
| **Header: x-integration-key** | `integrationKey` gerada na etapa anterior |
| **Body** | `form-data` |

**Campos do Body (form-data):**

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `file[]` | File (application/xml) | Arquivo XML do documento fiscal |
| `query` | Text (application/json) | `{"boxeFile": true}` se BOX-e ativo; `{"boxeFile": false}` caso contrário |
| `fileComplement[]` | File (opcional) | XML com leiaute específico para mapeamento de códigos do ERP |

**Retorno:** ID de envio + mensagem `"Aguardando processamento. Por favor aguarde o arquivo ser processado."`

---

### 3.5 Consulta de Status do Envio

Após o envio, é possível verificar se o documento foi processado e armazenado corretamente.

| Atributo | Valor |
|----------|-------|
| **Método** | `GET` |
| **URL** | `https://api.onvio.com.br/dominio/invoice/v3/batches/{id_envio}` |
| **Header: Authorization** | `Bearer {access_token}` |
| **Header: x-integration-key** | `integrationKey` |

**Retorno de sucesso:** `"Arquivo armazenado na API"`

> **Exemplo de URL completa:** `https://api.onvio.com.br/dominio/invoice/v3/batches/1099D9899A36411381D7142953850266`

---

## 4. Fluxo Completo de Integração

O processo de integração segue uma sequência bem definida de cinco etapas. A tabela abaixo resume cada fase com suas respectivas responsabilidades:

| Etapa | Ação | Endpoint | Frequência |
|-------|------|----------|------------|
| **1** | Gerar Token de Acesso | `POST /oauth/token` | 1x por dia |
| **2** | Confirmar Chave do Cliente | `GET /activation/info` | 1x por cliente (primeira vez) |
| **3** | Gerar Integration Key | `POST /activation/enable` | 1x por cliente (permanente) |
| **4** | Enviar Documento Fiscal (XML) | `POST /invoice/v3/batches` | A cada emissão de nota |
| **5** | Consultar Status do Envio | `GET /invoice/v3/batches/{id}` | Após cada envio |

---

## 5. Documentos Fiscais Suportados

A API aceita os principais tipos de documentos fiscais eletrônicos utilizados no Brasil, com seus respectivos leiautes XML:

| Documento | Sigla | Versão XML | Padrão |
|-----------|-------|------------|--------|
| Nota Fiscal Eletrônica | NF-e | 4.0 | Portal da NF-e (SEFAZ) |
| Nota Fiscal de Consumidor Eletrônica | NFC-e | 4.0 | Portal da NF-e (SEFAZ) |
| Nota Fiscal de Serviço Eletrônica | NFS-e | 1.00 | Leiaute próprio Domínio |
| Cupom Fiscal Eletrônico | CF-e | 0.07 ou 0.08 | SEFAZ SP |
| Conhecimento de Transporte Eletrônico | CT-e | 3.0 | Portal do CT-e |
| CT-e Operação Subcontratada | CT-eOS | 3.0 | Portal do CT-e |
| Baixa de Parcelas | — | 1.00 | Leiaute próprio Domínio |

---

## 6. Possibilidades de Integração

### 6.1 Integração Automática ERP → Domínio

A integração principal consiste no envio automático de documentos fiscais do ERP para o sistema contábil Domínio. Nesse cenário, cada vez que uma nota fiscal é emitida no ERP, o sistema automaticamente envia o XML para a API, que o disponibiliza para o escritório de contabilidade sem qualquer intervenção manual. Esse modelo é especialmente valioso para empresas com alto volume de emissão de notas, onde o processo manual seria inviável.

### 6.2 Armazenamento em Nuvem com BOX-e

Quando o escritório de contabilidade possui o módulo BOX-e ativo, todos os documentos enviados via API são automaticamente arquivados na nuvem pelo prazo legal de 5 anos. O parâmetro `{"boxeFile": true}` no corpo da requisição de envio ativa esse comportamento. O BOX-e é disponível para usuários do **Domínio Plus** (contratação adicional) e está incluído no **Domínio Premium**.

### 6.3 Integração Multi-Cliente

Um único ERP pode estar integrado com múltiplos escritórios de contabilidade e múltiplos clientes. Cada cliente possui sua própria `x-integration-key` fornecida pelo contador, e o ERP gera uma `integrationKey` exclusiva para cada um. O token de acesso, por sua vez, é único para o ERP e compartilhado entre todos os clientes, sendo renovado uma vez por dia.

### 6.4 Integração de Baixas de Parcelas

Além de documentos fiscais, a API suporta o envio de informações de **baixas de parcelas** (pagamentos e recebimentos), permitindo que o ERP transmita dados financeiros para o Domínio de forma automática. Isso possibilita uma visão contábil mais completa, integrando tanto os documentos fiscais quanto os registros financeiros.

### 6.5 Ambiente de Homologação para Desenvolvimento

Antes de colocar a integração em produção, é possível solicitar um **ambiente de homologação** para testes. O desenvolvedor fornece um CNPJ de exemplo e recebe credenciais de teste, permitindo validar todo o fluxo de integração sem impactar dados reais. Esse ambiente é essencial para garantir a qualidade da implementação.

### 6.6 Integração com Portal do Cliente

Paralelamente à integração via API, o sistema Domínio oferece um Portal do Cliente onde documentos podem ser enviados manualmente por diferentes canais: upload de arquivos XML, busca automática de NF-e via SEFAZ, envio por e-mail ou interface web. Esse canal complementa a integração automática para casos excepcionais ou clientes sem ERP integrado.

---

## 7. Recursos para Desenvolvedores

A Thomson Reuters disponibiliza uma Central do Desenvolvedor com recursos completos para facilitar a implementação:

| Recurso | Descrição | Disponibilidade |
|---------|-----------|-----------------|
| **Postman Collection** | Collection completa para testes de todos os endpoints | Download gratuito |
| **Exemplos em C#** | Código de exemplo para integração em C# | Central do Desenvolvedor |
| **Exemplos em Delphi** | Código de exemplo para integração em Delphi | Central do Desenvolvedor |
| **Exemplos em Java** | Código de exemplo para integração em Java | Central do Desenvolvedor |
| **Exemplos em PHP** | Código de exemplo para integração em PHP | Central do Desenvolvedor |
| **Exemplos em Python** | Código de exemplo para integração em Python | Central do Desenvolvedor |
| **Exemplos em Node.js** | Código de exemplo para integração em Node.js | Central do Desenvolvedor |
| **Exemplos em Visual Basic** | Código de exemplo para integração em VB | Central do Desenvolvedor |
| **Leiautes XML** | Especificações completas dos formatos aceitos | Developer Portal |
| **Masterclass** | Vídeo explicativo sobre o processo de integração | Central do Desenvolvedor |

---

## 8. Como Iniciar a Integração

O processo para iniciar uma integração com a API Domínio envolve as seguintes etapas:

**Passo 1 — Solicitação de Credenciais:** Enviar e-mail para `api.dominio@tr.com` informando o nome e e-mail do sistema ERP. O prazo de resposta é de até 1 dia útil, com o fornecimento das chaves `Client ID` e `Client Secret`.

**Passo 2 — Homologação:** Solicitar ambiente de homologação fornecendo um CNPJ de exemplo para testes. Validar todo o fluxo de integração nesse ambiente antes de ir para produção.

**Passo 3 — Desenvolvimento:** Utilizar os exemplos de código disponíveis na Central do Desenvolvedor e a Postman Collection para implementar a integração na linguagem de programação do ERP.

**Passo 4 — Produção:** Após validação completa em homologação, ativar a integração em produção com as credenciais definitivas.

---

## 9. Canais de Suporte Técnico

| Canal | Contato |
|-------|---------|
| **Email Principal** | api.dominio@tr.com |
| **Email Alternativo** | api.dominio@thomsonreuters.com |
| **Telefone / WhatsApp** | (11) 5047-2396 |
| **Skype** | leonardosteiner@hotmail.com |
| **Portal de Suporte** | https://suporte.dominioatendimento.com |
| **Cadastro de Parceiro** | https://www.dominiosistemas.com.br/solucoes/integracao-com-erp/ |

---

## 10. Considerações Importantes

A API possui algumas limitações e regras de uso que devem ser observadas durante a implementação. O limite de 40 requisições diárias para geração de token é um ponto crítico — o excesso pode resultar em bloqueio da integração e, em casos recorrentes, na desativação do acesso. O token deve ser gerado uma única vez por dia e reutilizado em todas as operações daquele período.

As chaves de integração (`x-integration-key` e `integrationKey`) são permanentes e exclusivas por cliente, enquanto o token de acesso é renovável diariamente e compartilhado entre todos os clientes do mesmo ERP. Essa distinção é fundamental para a arquitetura correta da integração.

Por fim, o acesso à documentação técnica completa, incluindo especificações detalhadas de leiautes e exemplos de código, requer cadastro prévio no Developer Portal da Thomson Reuters ou contato direto com a equipe de API da Domínio Sistemas.

---

## Referências

[1] Domínio Sistemas — Documentação Integração API para ERPs: https://suporte.dominioatendimento.com/central/faces/solucao.html?codigo=8476

[2] Domínio Sistemas — Como importar notas Box-e no Sistema Domínio: https://suporte.dominioatendimento.com/central/faces/solucao.html?codigo=8931

[3] Domínio Sistemas — Integração com ERP: https://www.dominiosistemas.com.br/solucoes/integracao-com-erp/

[4] Domínio Sistemas — Módulo BOX-e: https://www.dominiosistemas.com.br/solucoes/modulo-box-e/

[5] Domínio Sistemas — Central do Desenvolvedor: https://www.dominiosistemas.com.br/lp-centraldodesenvolvedor-api/

[6] Thomson Reuters Developer Portal — Onvio BR Accounting API: https://developerportal.thomsonreuters.com/onvio-br-accounting-api

[7] Thomson Reuters Developer Portal — Documentação API: https://developerportal.thomsonreuters.com/onvio-br-accounting-api/documents/documentao-api
