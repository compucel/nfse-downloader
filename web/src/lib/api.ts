const API_URL = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '')

export async function apiFetch(path: string, options: RequestInit = {}, token?: string) {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  }
  if (token) headers['Authorization'] = `Bearer ${token}`
  const res = await fetch(`${API_URL}${path}`, { ...options, headers })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    const detail = err.detail ?? err.message ?? String(res.status)
    throw new Error(typeof detail === 'object' ? JSON.stringify(detail) : String(detail))
  }
  return res.json()
}

export async function startDownload(configId: string, token: string) {
  return apiFetch('/api/nfse/download', {
    method: 'POST',
    body: JSON.stringify({ config_id: configId }),
  }, token)
}

export async function getJob(jobId: string, token: string) {
  return apiFetch(`/api/nfse/jobs/${jobId}`, {}, token)
}

export async function getConfigs(token: string, orgId?: string | null) {
  const url = orgId ? `/api/nfse/configs?org_id=${encodeURIComponent(orgId)}` : '/api/nfse/configs'
  return apiFetch(url, {}, token)
}

export type ReportsFilters = {
  company_id?: string
  competencia?: string
  data_inicial?: string
  data_final?: string
  valor_min?: number
  valor_max?: number
  situacao?: string
  municipio?: string
  tipo_nfse?: 'emitida' | 'tomada'
  pessoa?: string
  limit?: number
  offset?: number
}

export async function getReports(token: string, filters: ReportsFilters = {}) {
  const params = new URLSearchParams()
  if (filters.company_id) params.set('company_id', filters.company_id)
  if (filters.competencia) params.set('competencia', filters.competencia)
  if (filters.data_inicial) params.set('data_inicial', filters.data_inicial)
  if (filters.data_final) params.set('data_final', filters.data_final)
  if (filters.valor_min != null) params.set('valor_min', String(filters.valor_min))
  if (filters.valor_max != null) params.set('valor_max', String(filters.valor_max))
  if (filters.situacao) params.set('situacao', filters.situacao)
  if (filters.municipio) params.set('municipio', filters.municipio)
  if (filters.tipo_nfse) params.set('tipo_nfse', filters.tipo_nfse)
  if (filters.pessoa) params.set('pessoa', filters.pessoa)
  if (filters.limit != null) params.set('limit', String(filters.limit))
  if (filters.offset != null) params.set('offset', String(filters.offset))
  const qs = params.toString()
  return apiFetch(`/api/nfse/reports${qs ? `?${qs}` : ''}`, {}, token)
}

export async function getReport(reportId: string, token: string) {
  return apiFetch(`/api/nfse/reports/${reportId}`, {}, token)
}

// ─── NF-e / NFC-e ───────────────────────────────────────────────────────────

export async function startNFeDownload(configId: string, token: string, force = false) {
  return apiFetch('/api/nfe/download', {
    method: 'POST',
    body: JSON.stringify({ config_id: configId, force }),
  }, token)
}

export async function getNFeJob(jobId: string, token: string) {
  return apiFetch(`/api/nfe/jobs/${jobId}`, {}, token)
}

export async function getNFeConfigs(token: string, orgId?: string | null) {
  const url = orgId ? `/api/nfe/configs?org_id=${encodeURIComponent(orgId)}` : '/api/nfe/configs'
  return apiFetch(url, {}, token)
}

export type NFeReportsFilters = {
  company_id?: string
  competencia?: string
  data_inicial?: string
  data_final?: string
  tipo_nf?: 'entrada' | 'saida'
  situacao?: string
  limit?: number
  offset?: number
}

export async function getNFeReports(token: string, filters: NFeReportsFilters = {}) {
  const params = new URLSearchParams()
  if (filters.company_id) params.set('company_id', filters.company_id)
  if (filters.competencia) params.set('competencia', filters.competencia)
  if (filters.data_inicial) params.set('data_inicial', filters.data_inicial)
  if (filters.data_final) params.set('data_final', filters.data_final)
  if (filters.tipo_nf) params.set('tipo_nf', filters.tipo_nf)
  if (filters.situacao) params.set('situacao', filters.situacao)
  if (filters.limit != null) params.set('limit', String(filters.limit))
  if (filters.offset != null) params.set('offset', String(filters.offset))
  const qs = params.toString()
  return apiFetch(`/api/nfe/reports${qs ? `?${qs}` : ''}`, {}, token)
}

export async function getNFeReport(reportId: string, token: string) {
  return apiFetch(`/api/nfe/reports/${reportId}`, {}, token)
}

// ─── CT-e ────────────────────────────────────────────────────────────────────

export async function startCTeDownload(configId: string, token: string) {
  return apiFetch('/api/cte/download', {
    method: 'POST',
    body: JSON.stringify({ config_id: configId }),
  }, token)
}

export async function getCTeJob(jobId: string, token: string) {
  return apiFetch(`/api/cte/jobs/${jobId}`, {}, token)
}

export async function getCTeConfigs(token: string, orgId?: string | null) {
  const url = orgId ? `/api/cte/configs?org_id=${encodeURIComponent(orgId)}` : '/api/cte/configs'
  return apiFetch(url, {}, token)
}

export type CTeReportsFilters = {
  company_id?: string
  competencia?: string
  data_inicial?: string
  data_final?: string
  tipo_cte?: 'emitido' | 'tomado'
  situacao?: string
  limit?: number
  offset?: number
}

export async function getCTeReports(token: string, filters: CTeReportsFilters = {}) {
  const params = new URLSearchParams()
  if (filters.company_id) params.set('company_id', filters.company_id)
  if (filters.competencia) params.set('competencia', filters.competencia)
  if (filters.data_inicial) params.set('data_inicial', filters.data_inicial)
  if (filters.data_final) params.set('data_final', filters.data_final)
  if (filters.tipo_cte) params.set('tipo_cte', filters.tipo_cte)
  if (filters.situacao) params.set('situacao', filters.situacao)
  if (filters.limit != null) params.set('limit', String(filters.limit))
  if (filters.offset != null) params.set('offset', String(filters.offset))
  const qs = params.toString()
  return apiFetch(`/api/cte/reports${qs ? `?${qs}` : ''}`, {}, token)
}

export async function getCTeReport(reportId: string, token: string) {
  return apiFetch(`/api/cte/reports/${reportId}`, {}, token)
}

export type BoxeTestSetup = {
  config: {
    config_id: string
    company_id: string
    company_name: string | null
    company_cnpj: string | null
    org_id: string | null
  }
  required_data: Array<{ key: string; description: string; where: string }>
  files: Array<{
    id: string
    report_id: string
    storage_path: string
    nfse_number: string | null
    emission_date: string | null
    value: number | null
    nsu: number | null
    file_type: string
    situacao?: string
    municipio_emissor?: string
    tomador_cnpj_cpf?: string
    tomador_nome?: string
    tipo_nfse?: string
  }>
}

export async function getBoxeTestSetup(configId: string, token: string): Promise<BoxeTestSetup> {
  return apiFetch(`/api/nfse/boxe-test-setup?config_id=${encodeURIComponent(configId)}`, {}, token)
}

export type BoxeCredentials = {
  client_id?: string
  client_secret?: string
  integration_key?: string
  x_integration_key?: string
}

export async function validateBoxeToken(
  clientId: string,
  clientSecret: string,
  token: string
) {
  return apiFetch('/api/nfse/boxe-test-validate-token', {
    method: 'POST',
    body: JSON.stringify({ client_id: clientId, client_secret: clientSecret }),
  }, token)
}

export async function validateBoxeKey(
  clientId: string,
  clientSecret: string,
  xIntegrationKey: string,
  token: string
) {
  return apiFetch('/api/nfse/boxe-test-validate-key', {
    method: 'POST',
    body: JSON.stringify({
      client_id: clientId,
      client_secret: clientSecret,
      x_integration_key: xIntegrationKey,
    }),
  }, token)
}

export async function runBoxeTestUpload(
  configId: string,
  storagePath: string,
  token: string,
  options?: {
    check_status?: boolean
    boxe?: boolean
    credentials?: BoxeCredentials
  }
) {
  const body: Record<string, unknown> = {
    config_id: configId,
    storage_path: storagePath,
    check_status: options?.check_status ?? true,
    boxe: options?.boxe ?? true,
  }
  if (options?.credentials?.client_id) body.client_id = options.credentials.client_id
  if (options?.credentials?.client_secret) body.client_secret = options.credentials.client_secret
  if (options?.credentials?.integration_key) body.integration_key = options.credentials.integration_key
  if (options?.credentials?.x_integration_key) body.x_integration_key = options.credentials.x_integration_key
  return apiFetch('/api/nfse/boxe-test-upload', {
    method: 'POST',
    body: JSON.stringify(body),
  }, token)
}
