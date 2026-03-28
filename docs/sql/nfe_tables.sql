-- Migration: criar tabelas para download NF-e / NFC-e
-- Executar no Supabase Dashboard > SQL Editor

-- 1. Relatórios de download NF-e / NFC-e
CREATE TABLE IF NOT EXISTS nfe_download_reports (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  company_id    UUID NOT NULL REFERENCES companies(id),
  org_id        UUID NOT NULL REFERENCES organizations(id),
  mod           TEXT NOT NULL DEFAULT '55',  -- '55' = NF-e, '65' = NFC-e
  started_at    TIMESTAMPTZ,
  finished_at   TIMESTAMPTZ,
  status        TEXT NOT NULL DEFAULT 'pending',  -- 'sucesso' | 'erro'
  period_start  DATE,
  period_end    DATE,
  total_files   INT DEFAULT 0,
  total_value   NUMERIC DEFAULT 0,
  error_message TEXT,
  created_at    TIMESTAMPTZ DEFAULT now()
);

-- 2. Arquivos individuais por relatório NF-e / NFC-e
CREATE TABLE IF NOT EXISTS nfe_download_files (
  id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  report_id             UUID NOT NULL REFERENCES nfe_download_reports(id),
  company_id            UUID NOT NULL REFERENCES companies(id),
  file_type             TEXT DEFAULT 'xml',     -- 'xml' | 'pdf'
  storage_path          TEXT,
  nfe_number            TEXT,                   -- nNF
  chave                 TEXT,                   -- chave de acesso 44 dígitos
  emission_date         DATE,
  value                 NUMERIC,
  nsu                   BIGINT,
  situacao              TEXT,                   -- 'Autorizada' | 'Cancelada'
  municipio_emitente    TEXT,
  emitente_cnpj         TEXT,
  emitente_nome         TEXT,
  destinatario_cnpj_cpf TEXT,
  destinatario_nome     TEXT,
  tipo_nf               TEXT,                   -- 'entrada' | 'saida'
  created_at            TIMESTAMPTZ DEFAULT now()
);

-- 3. RLS (ajuste conforme políticas do seu projeto)
ALTER TABLE nfe_download_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE nfe_download_files   ENABLE ROW LEVEL SECURITY;

-- Membros da org podem SELECT
CREATE POLICY "nfe_reports_org_select" ON nfe_download_reports
  FOR SELECT USING (
    org_id IN (
      SELECT org_id FROM memberships WHERE user_id = auth.uid()
    )
  );

CREATE POLICY "nfe_files_report_select" ON nfe_download_files
  FOR SELECT USING (
    report_id IN (
      SELECT id FROM nfe_download_reports
      WHERE org_id IN (
        SELECT org_id FROM memberships WHERE user_id = auth.uid()
      )
    )
  );

-- Service role (backend) pode INSERT
CREATE POLICY "nfe_reports_service_insert" ON nfe_download_reports
  FOR INSERT WITH CHECK (true);

CREATE POLICY "nfe_files_service_insert" ON nfe_download_files
  FOR INSERT WITH CHECK (true);
