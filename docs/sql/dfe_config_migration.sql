-- Migration: adicionar colunas ind_emit e ind_dest a company_dfe_config
-- Necessárias para NF-e, NFC-e e CT-e (controle de emitente/destinatário/tomador)
-- Executar no Supabase Dashboard > SQL Editor

ALTER TABLE company_dfe_config
  ADD COLUMN IF NOT EXISTS ind_emit INT DEFAULT 7,
  ADD COLUMN IF NOT EXISTS ind_dest INT DEFAULT 7;

-- ind_emit / ind_dest para NF-e (modelo 55 e 65):
--   0 = nenhum documento
--   1 = NF-e + eventos de cancelamento
--   2 = somente Carta de Correção (CCe)
--   4 = somente manifestações do destinatário
--   3 = 1+2, 5 = 1+4, 6 = 2+4, 7 = todos

-- Para CT-e (modelo 57):
--   ind_emit controla emitente
--   ind_dest controla tomador (ind_toma no SOAP, mas mapeado para ind_dest no DB)
--   0 = nenhum, 1 = CT-e + cancelamentos, 2 = somente CCe, 3 = todos
