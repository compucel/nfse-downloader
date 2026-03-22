# Como executar o frontend e realizar o teste

## 1. Configurar variáveis do frontend

Na pasta **`web/`**, crie um arquivo **`.env`** (ou copie de `.env.example`):

```env
VITE_SUPABASE_URL=https://seu-projeto.supabase.co
VITE_SUPABASE_ANON_KEY=sua_anon_key_do_supabase
VITE_API_URL=http://localhost:8000
```

Use o mesmo projeto Supabase da API (as mesmas URL e chave que você usa no app/login).

---

## 2. Subir a API

Em um terminal, na **raiz do projeto**:

```bash
cd d:\Cursor\Projetos\nfse-downloader
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000
```

Deixe esse terminal aberto. A API deve responder em `http://localhost:8000` (teste: `http://localhost:8000/health`).

---

## 3. Subir o frontend

Em **outro terminal**, na pasta **`web/`**:

```bash
cd d:\Cursor\Projetos\nfse-downloader\web
npm install
npm run dev
```

O Vite sobe o app (geralmente em `http://localhost:5173`). Abra esse endereço no navegador.

---

## 4. Realizar o teste no frontend

1. **Login**  
   Faça login com um usuário do Supabase (Auth). O app usa Supabase para autenticação.

2. **Execução**  
   - Vá na aba **Execução** (ou menu equivalente).  
   - No select, escolha a **configuração NFS-e** que você usa nos testes.  
   - Clique em **Iniciar download**.

3. **Aguardar**  
   A tela faz polling do job. Aguarde até aparecer **Concluído** ou **Erro**.

4. **Validar**  
   - Se **Concluído:** use **Ver relatório** e na tela de **Relatórios** confira o relatório e o download dos XMLs (signed URL).  
   - Se **Erro:** veja a mensagem exibida (ex.: certificado/senha, timeout).

---

## Resumo dos comandos

| O quê        | Onde              | Comando |
|-------------|-------------------|--------|
| API         | Raiz do projeto   | `python -m uvicorn api.main:app --host 0.0.0.0 --port 8000` |
| Frontend    | Pasta `web/`      | `npm install` e `npm run dev` |
| Teste script (opcional) | Raiz do projeto | `python api/run_test.py` (com API já rodando e `api/.env` com `API_KEY`) |

---

## Pré-requisitos (já existentes no seu projeto)

- **API:** `api/.env` com `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `JWT_SECRET`, `API_KEY` (e `DFE_CERT_PASS_PLAIN` se usar senha por empresa).
- **Supabase:** tabelas e bucket configurados; pelo menos uma config NFS-e ativa em `company_dfe_config` com certificado no bucket e empresa com `org_id`.

Detalhes dos fluxos (API, frontend e runner direto) estão em **`docs/TESTE_EXECUCAO.md`**.
