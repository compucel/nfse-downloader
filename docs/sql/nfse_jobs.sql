-- Optional: persist NFSe download jobs so they survive API restarts.
-- Run this in the Supabase SQL editor (same project as DocDelivery) if you set USE_JOBS_TABLE=true.

CREATE TABLE IF NOT EXISTS nfse_jobs (
  job_id UUID PRIMARY KEY,
  config_id UUID NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  report_id UUID,
  total_files INTEGER,
  error_message TEXT,
  started_at TIMESTAMPTZ,
  finished_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_nfse_jobs_config_status ON nfse_jobs (config_id, status);

-- RLS: allow service role (API uses service role). For anon/auth you may restrict by org via config_id -> company -> org_id.
ALTER TABLE nfse_jobs ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Service role full access nfse_jobs"
  ON nfse_jobs FOR ALL
  USING (true)
  WITH CHECK (true);
