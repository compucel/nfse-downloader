import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../contexts/Auth'
import { useOrg } from '../../contexts/Org'
import { getNFeConfigs, startNFeDownload, getNFeJob, getNFeReports } from '../../lib/api'

type Config = { id: string; company_id: string; dfe_type: string; companies: { name: string } | null }

type ReportRow = {
  id: string
  company_id: string
  started_at: string
  status: string
  total_files: number
  total_value: number | null
  companies: { name: string } | null
}

export default function NFeExecucao() {
  const { session } = useAuth()
  const { currentOrgId } = useOrg()
  const [configs, setConfigs] = useState<Config[]>([])
  const [selectedId, setSelectedId] = useState('')
  const [loading, setLoading] = useState(false)
  const [jobId, setJobId] = useState<string | null>(null)
  const [jobStatus, setJobStatus] = useState<string | null>(null)
  const [result, setResult] = useState<{ total_files?: number; report_id?: string; error_message?: string; logs?: string[] } | null>(null)
  const [error, setError] = useState('')
  const [rateLimitInfo, setRateLimitInfo] = useState<{ message: string; next_allowed_at: string; remaining_seconds: number } | null>(null)
  const [recentReports, setRecentReports] = useState<ReportRow[]>([])
  const [reportsLoading, setReportsLoading] = useState(false)

  const token = session?.access_token

  useEffect(() => {
    if (!token) return
    getNFeConfigs(token, currentOrgId).then(setConfigs).catch(() => setConfigs([]))
  }, [token, currentOrgId])

  useEffect(() => {
    if (!token) return
    setReportsLoading(true)
    getNFeReports(token, { limit: 10, offset: 0 })
      .then((data) => setRecentReports((data.reports || []) as ReportRow[]))
      .catch(() => setRecentReports([]))
      .finally(() => setReportsLoading(false))
  }, [token, result, jobStatus])

  useEffect(() => {
    if (!token || !jobId) return
    const t = setInterval(async () => {
      try {
        const j = await getNFeJob(jobId, token)
        setJobStatus(j.status)
        if (j.status === 'success' || j.status === 'error' || j.status === 'rate_limited') {
          setResult({ total_files: j.total_files, report_id: j.report_id, error_message: j.error_message, logs: j.logs })
          if (j.status === 'rate_limited') {
            setRateLimitInfo({ message: j.error_message ?? 'SEFAZ bloqueou temporariamente (cStat 656).', next_allowed_at: '', remaining_seconds: 3600 })
          }
          clearInterval(t)
        }
      } catch { clearInterval(t) }
    }, 3000)
    return () => clearInterval(t)
  }, [token, jobId])

  async function handleStart(force = false) {
    if (!selectedId || !token) return
    setError(''); setResult(null); setJobStatus('pending'); setLoading(true); setRateLimitInfo(null)
    try {
      const res = await startNFeDownload(selectedId, token, force)
      setJobId(res.job_id)
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : 'Erro ao iniciar'
      // Tenta parsear detalhe de rate limit (HTTP 425)
      try {
        const detail = JSON.parse(msg.replace(/^[^{]*/, ''))
        if (detail?.code === 'RATE_LIMITED') {
          setRateLimitInfo(detail)
          setJobStatus(null)
          setLoading(false)
          return
        }
      } catch { /* não é JSON */ }
      setError(msg)
      setJobStatus(null)
    } finally { setLoading(false) }
  }

  const selectedConfig = configs.find((c) => c.id === selectedId)

  return (
    <div>
      <h1 className="text-2xl font-semibold text-gray-800 mb-4">Execução – Download NF-e / NFC-e</h1>

      <div className="space-y-4 max-w-md mb-8">
        <div>
          <label className="block text-sm text-gray-600 mb-1">Configuração</label>
          <select value={selectedId} onChange={(e) => setSelectedId(e.target.value)}
            className="w-full border border-gray-300 rounded px-3 py-2">
            <option value="">Selecione</option>
            {configs.map((c) => (
              <option key={c.id} value={c.id}>
                {(c.companies as { name?: string })?.name ?? c.id}{' '}
                ({c.dfe_type === 'nfce' ? 'NFC-e' : 'NF-e'})
              </option>
            ))}
          </select>
        </div>
        {configs.length === 0 && (
          <p className="text-amber-700 bg-amber-50 border border-amber-200 rounded px-3 py-2 text-sm">
            Nenhuma configuração ativa. Crie uma em{' '}
            <Link to="/nfe/configuracoes" className="text-blue-600 hover:underline">Configurações NF-e</Link>.
          </p>
        )}
        {selectedConfig && (
          <p className="text-xs text-gray-500">
            Tipo: <strong>{selectedConfig.dfe_type === 'nfce' ? 'NFC-e (mod 65)' : 'NF-e (mod 55)'}</strong>
          </p>
        )}
        <button onClick={() => { void handleStart() }} disabled={loading || !selectedId}
          className="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700 disabled:opacity-50">
          Iniciar download
        </button>
        {error && <p className="text-red-600">{error}</p>}
        {rateLimitInfo && (
          <div className="p-3 bg-amber-50 border border-amber-300 rounded space-y-2">
            <p className="text-amber-800 text-sm font-medium">⚠ Rate limit SEFAZ</p>
            <p className="text-amber-700 text-sm">{rateLimitInfo.message}</p>
            <button onClick={() => { void handleStart(true) }}
              className="bg-amber-600 text-white px-3 py-1 rounded text-sm hover:bg-amber-700">
              Executar mesmo assim
            </button>
          </div>
        )}
        {jobStatus && <p className="text-gray-600">Status: <strong>{jobStatus}</strong></p>}
        {result && (
          <div className="p-3 bg-gray-100 rounded space-y-2">
            {result.error_message
              ? <p className="text-red-600">Erro: {result.error_message}</p>
              : <>
                <p>Concluído. {result.total_files ?? 0} arquivo(s).</p>
                {result.report_id && (
                  <Link to={`/nfe/relatorios?report=${result.report_id}`} className="text-blue-600 hover:underline">Ver relatório</Link>
                )}
              </>
            }
            {result.logs && result.logs.length > 0 && (
              <details className="mt-2">
                <summary className="text-xs text-gray-500 cursor-pointer">Log ({result.logs.length} linhas)</summary>
                <pre className="text-xs text-gray-700 bg-white border border-gray-200 rounded p-2 mt-1 max-h-48 overflow-y-auto whitespace-pre-wrap">
                  {result.logs.join('\n')}
                </pre>
              </details>
            )}
          </div>
        )}
      </div>

      <section>
        <h2 className="text-lg font-medium text-gray-800 mb-2">Últimas execuções NF-e / NFC-e</h2>
        {reportsLoading ? <p className="text-gray-500">Carregando…</p> : recentReports.length === 0 ? (
          <p className="text-gray-500">Nenhuma execução ainda.</p>
        ) : (
          <div className="overflow-x-auto border border-gray-200 rounded">
            <table className="w-full text-sm">
              <thead className="bg-gray-100">
                <tr>
                  <th className="text-left p-2">Data / Hora</th>
                  <th className="text-left p-2">Empresa</th>
                  <th className="text-left p-2">Status</th>
                  <th className="text-left p-2">Arquivos</th>
                  <th className="text-left p-2">Valor</th>
                  <th className="text-left p-2"></th>
                </tr>
              </thead>
              <tbody>
                {recentReports.map((r) => (
                  <tr key={r.id} className="border-t border-gray-100">
                    <td className="p-2">{new Date(r.started_at).toLocaleString()}</td>
                    <td className="p-2">{(r.companies as { name?: string })?.name ?? '-'}</td>
                    <td className="p-2">{r.status}</td>
                    <td className="p-2">{r.total_files}</td>
                    <td className="p-2">{r.total_value != null ? Number(r.total_value).toFixed(2) : '-'}</td>
                    <td className="p-2">
                      <Link to={`/nfe/relatorios?report=${r.id}`} className="text-blue-600 hover:underline">Ver relatório</Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
