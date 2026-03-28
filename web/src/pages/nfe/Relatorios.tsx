import React, { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { supabase } from '../../lib/supabase'
import { getNFeReports } from '../../lib/api'
import { useAuth } from '../../contexts/Auth'
import { useOrg } from '../../contexts/Org'

type Report = {
  id: string
  company_id: string
  mod: string
  started_at: string
  finished_at: string | null
  status: string
  period_start: string | null
  period_end: string | null
  total_files: number
  total_value: number | null
  error_message: string | null
  companies: { name: string } | null
}

type FileRow = {
  id: string
  storage_path: string
  nfe_number: string | null
  chave: string | null
  emission_date: string | null
  value: number | null
  nsu: string | null
  situacao?: string | null
  municipio_emitente?: string | null
  emitente_cnpj?: string | null
  emitente_nome?: string | null
  destinatario_cnpj_cpf?: string | null
  destinatario_nome?: string | null
  tipo_nf?: string | null
}

const BUCKET = 'document-delivery'

export default function NFeRelatorios() {
  const { session } = useAuth()
  const { currentOrgId } = useOrg()
  const [searchParams] = useSearchParams()
  const reportIdFromUrl = searchParams.get('report')
  const [reports, setReports] = useState<Report[]>([])
  const [loading, setLoading] = useState(true)
  const [expandedId, setExpandedId] = useState<string | null>(reportIdFromUrl)
  const [files, setFiles] = useState<Record<string, FileRow[]>>({})
  const [competencia, setCompetencia] = useState('')
  const [companyId, setCompanyId] = useState('')
  const [tipoNf, setTipoNf] = useState<'' | 'entrada' | 'saida'>('')
  const [appliedCompetencia, setAppliedCompetencia] = useState('')
  const [appliedCompanyId, setAppliedCompanyId] = useState('')
  const [appliedTipoNf, setAppliedTipoNf] = useState<'' | 'entrada' | 'saida'>('')
  const [companies, setCompanies] = useState<{ id: string; name: string }[]>([])
  const [selectedPaths, setSelectedPaths] = useState<Set<string>>(new Set())

  function applyFilters() {
    setAppliedCompanyId(companyId)
    setAppliedCompetencia(competencia.trim())
    setAppliedTipoNf(tipoNf)
    setFiles({})
  }

  useEffect(() => {
    if (!session) return
    async function loadCompanies() {
      let q = supabase.from('companies').select('id, name').order('name')
      if (currentOrgId) q = q.eq('org_id', currentOrgId)
      const { data } = await q
      setCompanies((data || []) as { id: string; name: string }[])
    }
    loadCompanies()
  }, [session, currentOrgId])

  useEffect(() => {
    if (!session?.access_token) return
    setLoading(true)
    async function load() {
      try {
        const useApi = appliedTipoNf === 'entrada' || appliedTipoNf === 'saida' || appliedCompetencia
        if (useApi) {
          const data = await getNFeReports(session!.access_token, {
            company_id: appliedCompanyId || undefined,
            competencia: appliedCompetencia || undefined,
            tipo_nf: appliedTipoNf || undefined,
          })
          const list = (data.reports || []) as Report[]
          setReports(list)
          setFiles((prev) => {
            const next = { ...prev }
            list.forEach((r) => {
              const fl = (r as Report & { files?: FileRow[] }).files
              if (fl?.length) next[r.id] = fl
            })
            return next
          })
        } else {
          let q = supabase
            .from('nfe_download_reports')
            .select('id, company_id, mod, started_at, finished_at, status, period_start, period_end, total_files, total_value, error_message, companies(name)')
            .order('started_at', { ascending: false })
          if (currentOrgId) q = q.eq('org_id', currentOrgId)
          if (appliedCompanyId) q = q.eq('company_id', appliedCompanyId)
          const { data, error } = await q
          if (error) throw error
          setReports((data || []) as Report[])
        }
      } catch (e) {
        console.error(e); setReports([])
      } finally { setLoading(false) }
    }
    load()
  }, [session, currentOrgId, appliedCompetencia, appliedCompanyId, appliedTipoNf])

  const expandedIdStr = expandedId ?? ''
  useEffect(() => {
    if (!expandedIdStr || files[expandedIdStr]) return
    async function loadFiles() {
      const { data, error } = await supabase
        .from('nfe_download_files')
        .select('id, storage_path, nfe_number, chave, emission_date, value, nsu, situacao, municipio_emitente, emitente_cnpj, emitente_nome, destinatario_cnpj_cpf, destinatario_nome, tipo_nf')
        .eq('report_id', expandedIdStr)
      if (!error) setFiles((f) => ({ ...f, [expandedIdStr]: (data || []) as FileRow[] }))
    }
    loadFiles()
  }, [expandedIdStr, files])

  async function downloadFile(storagePath: string) {
    const { data, error } = await supabase.storage.from(BUCKET).createSignedUrl(storagePath, 300)
    if (!error && data?.signedUrl) window.open(data.signedUrl, '_blank')
  }

  function toggleSelected(storagePath: string) {
    setSelectedPaths((prev) => {
      const next = new Set(prev)
      if (next.has(storagePath)) next.delete(storagePath); else next.add(storagePath)
      return next
    })
  }

  async function downloadSelected() {
    for (const path of selectedPaths) {
      const { data, error } = await supabase.storage.from(BUCKET).createSignedUrl(path, 300)
      if (!error && data?.signedUrl) window.open(data.signedUrl, '_blank')
    }
    setSelectedPaths(new Set())
  }

  const totalFiles = reports.reduce((s, r) => s + (r.total_files ?? 0), 0)
  const totalValue = reports.reduce((s, r) => s + (r.total_value ?? 0), 0)

  if (loading) return <p className="text-gray-500">Carregando…</p>

  return (
    <div>
      <h1 className="text-2xl font-semibold text-gray-800 mb-4">Relatórios NF-e / NFC-e</h1>
      <div className="flex flex-wrap gap-4 mb-4 items-center">
        <select value={companyId} onChange={(e) => setCompanyId(e.target.value)}
          className="border border-gray-300 rounded px-3 py-1">
          <option value="">Todas as empresas</option>
          {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <input type="text" placeholder="Competência (YYYY-MM)" value={competencia}
          onChange={(e) => setCompetencia(e.target.value)}
          className="border border-gray-300 rounded px-3 py-1" />
        <select value={tipoNf} onChange={(e) => setTipoNf((e.target.value || '') as '' | 'entrada' | 'saida')}
          className="border border-gray-300 rounded px-3 py-1">
          <option value="">Todos</option>
          <option value="saida">Saída (emitidas)</option>
          <option value="entrada">Entrada (recebidas)</option>
        </select>
        <button type="button" onClick={applyFilters}
          className="bg-blue-600 text-white rounded px-4 py-1.5 hover:bg-blue-700">Filtrar</button>
        <div className="text-sm text-gray-600">
          {appliedCompetencia ? `Totais (${appliedCompetencia}):` : 'Totais gerais:'}{' '}
          <strong>{reports.length}</strong> relatório(s), <strong>{totalFiles}</strong> arquivo(s),{' '}
          valor <strong>R$ {totalValue.toFixed(2)}</strong>
        </div>
      </div>
      <div className="overflow-x-auto border border-gray-200 rounded">
        <table className="w-full text-sm">
          <thead className="bg-gray-100">
            <tr>
              <th className="text-left p-2 w-8"></th>
              <th className="text-left p-2">Empresa</th>
              <th className="text-left p-2">Mod</th>
              <th className="text-left p-2">Período</th>
              <th className="text-left p-2">Arquivos</th>
              <th className="text-left p-2">Valor</th>
              <th className="text-left p-2">Status</th>
              <th className="text-left p-2">Execução</th>
            </tr>
          </thead>
          <tbody>
            {reports.map((r) => (
              <React.Fragment key={r.id}>
                <tr className="border-t border-gray-100 cursor-pointer hover:bg-gray-50"
                  onClick={() => setExpandedId(expandedId === r.id ? null : r.id)}>
                  <td className="p-2">{expandedId === r.id ? '▼' : '▶'}</td>
                  <td className="p-2">{(r.companies as { name?: string })?.name ?? '-'}</td>
                  <td className="p-2">{r.mod === '65' ? 'NFC-e' : 'NF-e'}</td>
                  <td className="p-2">{r.period_start ?? '-'} – {r.period_end ?? '-'}</td>
                  <td className="p-2">{r.total_files}</td>
                  <td className="p-2">{r.total_value != null ? Number(r.total_value).toFixed(2) : '-'}</td>
                  <td className="p-2">{r.status}</td>
                  <td className="p-2">{new Date(r.started_at).toLocaleString()}</td>
                </tr>
                {expandedId === r.id && (
                  <tr key={`${r.id}-files`}>
                    <td colSpan={10} className="p-4 bg-gray-50">
                      {!(files[r.id]?.length) ? (
                        <p className="text-gray-500 text-sm">Carregando arquivos…</p>
                      ) : (
                        <div className="space-y-2">
                          {selectedPaths.size > 0 && (
                            <button onClick={(ev) => { ev.stopPropagation(); downloadSelected() }}
                              className="text-sm bg-blue-600 text-white px-2 py-1 rounded hover:bg-blue-700">
                              Baixar selecionados ({selectedPaths.size})
                            </button>
                          )}
                          <table className="w-full min-w-[500px] text-sm">
                            <thead>
                              <tr>
                                <th className="text-left py-1 w-8"></th>
                                <th className="text-left py-1">Número</th>
                                <th className="text-left py-1">Emissão</th>
                                <th className="text-left py-1">Valor</th>
                                <th className="text-left py-1">NSU</th>
                                <th className="text-left py-1">Situação</th>
                                <th className="text-left py-1">Tipo</th>
                                <th className="text-left py-1">Município</th>
                                <th className="text-left py-1">Destinatário</th>
                                <th className="text-left py-1">Ação</th>
                              </tr>
                            </thead>
                            <tbody>
                              {(files[r.id] || []).map((f) => (
                                <tr key={f.id}>
                                  <td className="py-1">
                                    <input type="checkbox" checked={selectedPaths.has(f.storage_path)}
                                      onChange={(ev) => { ev.stopPropagation(); toggleSelected(f.storage_path) }}
                                      onClick={(ev) => ev.stopPropagation()} />
                                  </td>
                                  <td className="py-1">{f.nfe_number ?? '-'}</td>
                                  <td className="py-1">{f.emission_date ?? '-'}</td>
                                  <td className="py-1">{f.value != null ? Number(f.value).toFixed(2) : '-'}</td>
                                  <td className="py-1">{f.nsu ?? '-'}</td>
                                  <td className="py-1">{f.situacao ?? '-'}</td>
                                  <td className="py-1">{f.tipo_nf === 'saida' ? 'Saída' : f.tipo_nf === 'entrada' ? 'Entrada' : '-'}</td>
                                  <td className="py-1">{f.municipio_emitente ?? '-'}</td>
                                  <td className="py-1">{(f.destinatario_nome || f.destinatario_cnpj_cpf) || '-'}</td>
                                  <td className="py-1">
                                    <button onClick={(ev) => { ev.stopPropagation(); downloadFile(f.storage_path) }}
                                      className="text-blue-600 hover:underline">Baixar</button>
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </td>
                  </tr>
                )}
              </React.Fragment>
            ))}
          </tbody>
        </table>
      </div>
      {reports.length === 0 && <p className="text-gray-500 mt-4">Nenhum relatório.</p>}
    </div>
  )
}
