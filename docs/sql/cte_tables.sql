-- Migration: criar tabelas para download CT-e
-- Executar no Supabase Dashboard > SQL Editor

-- 1. Relatórios de download CT-e
CREATE TABLE IF NOT EXISTS cte_download_reports (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  company_id    UUID NOT NULL REFERENCES companies(id),
  org_id        UUID NOT NULL REFERENCES organizations(id),
  mod           TEXT NOT NULL DEFAULT '57',  -- '57' = CT-e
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

-- 2. Arquivos individuais por relatório CT-e
CREATE TABLE IF NOT EXISTS cte_download_files (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  report_id     UUID NOT NULL REFERENCES cte_download_reports(id),
  company_id    UUID NOT NULL REFERENCES companies(id),
  file_type     TEXT DEFAULT 'xml',   -- 'xml'
  storage_path  TEXT,
  cte_number    TEXT,                 -- nCT
  chave         TEXT,                 -- chave de acesso 44 dígitos
  emission_date DATE,
  value         NUMERIC,              -- vTPrest
  nsu           BIGINT,
  situacao      TEXT,                 -- 'Autorizada' | 'Cancelada'
  emitente_cnpj TEXT,
  emitente_nome TEXT,
  tomador_cnpj  TEXT,
  tomador_nome  TEXT,
  tipo_cte      TEXT,                 -- 'emitido' | 'tomado'
  created_at    TIMESTAMPTZ DEFAULT now()
);

-- 3. RLS
ALTER TABLE cte_download_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE cte_download_files   ENABLE ROW LEVEL SECURITY;

CREATE POLICY "cte_reports_org_select" ON cte_download_reports
  FOR SELECT USING (
    org_id IN (
      SELECT org_id FROM memberships WHERE user_id = auth.uid()
    )
  );

CREATE POLICY "cte_files_report_select" ON cte_download_files
  FOR SELECT USING (
    report_id IN (
      SELECT id FROM cte_download_reports
      WHERE org_id IN (
        SELECT org_id FROM memberships WHERE user_id = auth.uid()
      )
    )
  );

CREATE POLICY "cte_reports_service_insert" ON cte_download_reports
  FOR INSERT WITH CHECK (true);

CREATE POLICY "cte_files_service_insert" ON cte_download_files
  FOR INSERT WITH CHECK (true);
