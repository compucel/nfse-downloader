-- Novos campos em nfse_download_files para filtros de relatórios (situação da nota, município, tomador).
-- Executar no Supabase quando for ativar os filtros. Registros existentes ficam com NULL nesses campos.

ALTER TABLE nfse_download_files
  ADD COLUMN IF NOT EXISTS situacao TEXT,
  ADD COLUMN IF NOT EXISTS municipio_emissor TEXT,
  ADD COLUMN IF NOT EXISTS tomador_cnpj_cpf TEXT,
  ADD COLUMN IF NOT EXISTS tomador_nome TEXT,
  ADD COLUMN IF NOT EXISTS tipo_nfse TEXT;

-- Índices opcionais para filtros por situação, município, tipo (emitida/tomada) e busca por pessoa (ilike)
-- CREATE INDEX IF NOT EXISTS idx_nfse_download_files_situacao ON nfse_download_files(situacao);
-- CREATE INDEX IF NOT EXISTS idx_nfse_download_files_municipio ON nfse_download_files(municipio_emissor);
-- CREATE INDEX IF NOT EXISTS idx_nfse_download_files_tomador ON nfse_download_files(tomador_cnpj_cpf, tomador_nome);
-- CREATE INDEX IF NOT EXISTS idx_nfse_download_files_tipo_nfse ON nfse_download_files(tipo_nfse);
