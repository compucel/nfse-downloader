import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../contexts/Auth'
import { useOrg } from '../contexts/Org'
import { getConfigs, startDownload, getJob, getReports } from '../lib/api'

type Config = { id: string; company_id: string; companies: { name: string } | null }

type ReportRow = {
  id: string
  company_id: string
  started_at: string
  status: string
  total_files: number
  total_value: number | null
  companies: { name: string } | null
}

export default function Execucao() {
  const { session } = useAuth()
  const { currentOrgId } = useOrg()
  const [configs, setConfigs] = useState<Config[]>([])
  const [selectedId, setSelectedId] = useState('')
  const [loading, setLoading] = useState(false)
  const [jobId, setJobId] = useState<string | null>(null)
  const [jobStatus, setJobStatus] = useState<string | null>(null)
  const [result, setResult] = useState<{ total_files?: number; report_id?: string; error_message?: string } | null>(null)
  const [error, setError] = useState('')
  const [recentReports, setRecentReports] = useState<ReportRow[]>([])
  const [reportsLoading, setReportsLoading] = useState(false)

  const token = session?.access_token

  useEffect(() => {
    if (!token) return
    getConfigs(token, currentOrgId).then(setConfigs).catch(() => setConfigs([]))
  }, [token, currentOrgId])

  useEffect(() => {
    if (!token) return
    setReportsLoading(true)
    getReports(token, { limit: 10, offset: 0 })
      .then((data) => setRecentReports((data.reports || []) as ReportRow[]))
      .catch(() => setRecentReports([]))
      .finally(() => setReportsLoading(false))
  }, [token, result, jobStatus])

  useEffect(() => {
    if (!token || !jobId) return
    const t = setInterval(async () => {
      try {
        const j = await getJob(jobId, token)
        setJobStatus(j.status)
        if (j.status === 'success' || j.status === 'error') {
          setResult({
            total_files: j.total_files,
            report_id: j.report_id,
            error_message: j.error_message,
          })
          clearInterval(t)
        }
      } catch {
        clearInterval(t)
      }
    }, 3000)
    return () => clearInterval(t)
  }, [token, jobId])

  async function handleStart() {
    if (!selectedId || !token) return
    setError('')
    setResult(null)
    setJobStatus('pending')
    setLoading(true)
    try {
      const res = await startDownload(selectedId, token)
      setJobId(res.job_id)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Erro ao iniciar')
      setJobStatus(null)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div>
      <h1 className="text-2xl font-semibold text-gray-800 mb-4">Execução – Download NFS-e</h1>

      <div className="space-y-4 max-w-md mb-8">
        <div>
          <label className="block text-sm text-gray-600 mb-1">Configuração</label>
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="w-full border border-gray-300 rounded px-3 py-2"
          >
            <option value="">Selecione</option>
            {configs.map((c) => (
              <option key={c.id} value={c.id}>
                {(c.companies as { name?: string })?.name ?? c.id}
              </option>
            ))}
          </select>
        </div>
        {configs.length === 0 && (
          <p className="text-amber-700 bg-amber-50 border border-amber-200 rounded px-3 py-2 text-sm">
            Nenhuma configuração ativa disponível. Crie uma configuração NFS-e em{' '}
            <Link to="/configuracoes" className="text-blue-600 hover:underline">Configurações</Link> para poder iniciar downloads.
          </p>
        )}
        <button
          onClick={handleStart}
          disabled={loading || !selectedId}
          className="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700 disabled:opacity-50"
        >
          Iniciar download
        </button>
        {error && <p className="text-red-600">{error}</p>}
        {jobStatus && (
          <p className="text-gray-600">
            Status: <strong>{jobStatus}</strong>
          </p>
        )}
        {result && (
          <div className="p-3 bg-gray-100 rounded">
            {result.error_message ? (
              <p className="text-red-600">Erro: {result.error_message}</p>
            ) : (
              <>
                <p>Concluído. {result.total_files ?? 0} arquivo(s).</p>
                {result.report_id && (
                  <Link to={`/relatorios?report=${result.report_id}`} className="text-blue-600 hover:underline">
                    Ver relatório
                  </Link>
                )}
              </>
            )}
          </div>
        )}
      </div>

      <section>
        <h2 className="text-lg font-medium text-gray-800 mb-2">Últimas execuções</h2>
        <p className="text-sm text-gray-500 mb-3">
          Relatórios gerados pelos downloads (cada linha é uma execução).
        </p>
        {reportsLoading ? (
          <p className="text-gray-500">Carregando…</p>
        ) : recentReports.length === 0 ? (
          <p className="text-gray-500">Nenhuma execução ainda. Inicie um download acima.</p>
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
                      <Link to={`/relatorios?report=${r.id}`} className="text-blue-600 hover:underline">
                        Ver relatório
                      </Link>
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
