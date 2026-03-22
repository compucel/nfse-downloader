import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { supabase } from '../lib/supabase'
import { useAuth } from '../contexts/Auth'
import { useOrg } from '../contexts/Org'

const BUCKET = 'document-delivery'
const CERT_PREFIX = 'dfe/certs'

type Company = { id: string; name: string }

export default function ConfigForm() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { session } = useAuth()
  const { currentOrgId } = useOrg()
  const isEdit = Boolean(id)

  const [companies, setCompanies] = useState<Company[]>([])
  const [company_id, setCompany_id] = useState('')
  const [certFile, setCertFile] = useState<File | null>(null)
  const [certPassword, setCertPassword] = useState('')
  const [last_nsu, setLast_nsu] = useState('')
  const [download_pdf, setDownload_pdf] = useState(false)
  const [delay_seconds, setDelay_seconds] = useState(1)
  const [timeout, setTimeout] = useState(300)
  const [is_active, setIs_active] = useState(true)
  const [loading, setLoading] = useState(false)
  const [loadError, setLoadError] = useState('')
  const [submitError, setSubmitError] = useState('')

  useEffect(() => {
    if (!session) return
    let q = supabase.from('companies').select('id, name').order('name')
    if (currentOrgId) q = q.eq('org_id', currentOrgId)
    q.then(({ data }) => setCompanies((data || []) as Company[]))
  }, [session, currentOrgId])

  useEffect(() => {
    if (!id || !session) return
    async function load() {
      const { data, error } = await supabase
        .from('company_dfe_config')
        .select('*')
        .eq('id', id)
        .eq('dfe_type', 'nfse')
        .single()
      if (error) {
        setLoadError(error.message)
        return
      }
      setCompany_id(data.company_id)
      setCertPassword(data.cert_pass_encrypted || '')
      setLast_nsu(data.last_nsu || '')
      setDownload_pdf(Boolean(data.download_pdf))
      setDelay_seconds(Number(data.delay_seconds) ?? 1)
      setTimeout(Number(data.timeout) ?? 300)
      setIs_active(Boolean(data.is_active))
    }
    load()
  }, [id, session])

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setSubmitError('')
    if (!company_id) {
      setSubmitError('Selecione a empresa.')
      return
    }
    if (!isEdit && !certFile) {
      setSubmitError('Envie o arquivo do certificado (.pfx).')
      return
    }
    setLoading(true)
    try {
      let cert_storage_path: string | null = null
      if (certFile) {
        const path = `${CERT_PREFIX}/${company_id}/certificado.pfx`
        const { error: uploadErr } = await supabase.storage.from(BUCKET).upload(path, certFile, { upsert: true })
        if (uploadErr) throw uploadErr
        cert_storage_path = path
      }

      if (isEdit && id) {
        const payload: Record<string, unknown> = {
          cert_pass_encrypted: certPassword || null,
          last_nsu: last_nsu || null,
          download_pdf: download_pdf,
          delay_seconds: delay_seconds,
          timeout: timeout,
          is_active: is_active,
          updated_at: new Date().toISOString(),
        }
        if (cert_storage_path) payload.cert_storage_path = cert_storage_path
        const { error } = await supabase.from('company_dfe_config').update(payload).eq('id', id)
        if (error) throw error
      } else {
        const { error } = await supabase.from('company_dfe_config').insert({
          company_id,
          dfe_type: 'nfse',
          cert_storage_path: cert_storage_path || `${CERT_PREFIX}/${company_id}/certificado.pfx`,
          cert_pass_encrypted: certPassword || null,
          last_nsu: last_nsu || null,
          download_pdf: download_pdf,
          delay_seconds: delay_seconds,
          timeout: timeout,
          is_active: is_active,
        })
        if (error) throw error
      }
      navigate('/configuracoes', { replace: true })
    } catch (err: unknown) {
      setSubmitError(err instanceof Error ? err.message : 'Erro ao salvar')
    } finally {
      setLoading(false)
    }
  }

  if (loadError) return <p className="text-red-600">{loadError}</p>

  return (
    <div>
      <h1 className="text-2xl font-semibold text-gray-800 mb-4">
        {isEdit ? 'Editar configuração NFS-e' : 'Nova configuração NFS-e'}
      </h1>
      <form onSubmit={handleSubmit} className="max-w-lg space-y-4">
        <div>
          <label className="block text-sm text-gray-600 mb-1">Empresa</label>
          <select
            value={company_id}
            onChange={(e) => setCompany_id(e.target.value)}
            className="w-full border border-gray-300 rounded px-3 py-2"
            required
            disabled={isEdit}
          >
            <option value="">Selecione</option>
            {companies.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
          {isEdit && <p className="text-xs text-gray-500 mt-1">Empresa não pode ser alterada na edição.</p>}
        </div>
        <div>
          <label className="block text-sm text-gray-600 mb-1">Certificado (.pfx)</label>
          <input
            type="file"
            accept=".pfx"
            onChange={(e) => setCertFile(e.target.files?.[0] || null)}
            className="w-full border border-gray-300 rounded px-3 py-2"
          />
          {isEdit && <p className="text-xs text-gray-500 mt-1">Deixe em branco para manter o certificado atual.</p>}
        </div>
        <div>
          <label className="block text-sm text-gray-600 mb-1">Senha do certificado</label>
          <input
            type="password"
            value={certPassword}
            onChange={(e) => setCertPassword(e.target.value)}
            className="w-full border border-gray-300 rounded px-3 py-2"
            placeholder="Opcional se usar variável no backend"
          />
        </div>
        <div>
          <label className="block text-sm text-gray-600 mb-1">Last NSU</label>
          <input
            type="text"
            value={last_nsu}
            onChange={(e) => setLast_nsu(e.target.value)}
            className="w-full border border-gray-300 rounded px-3 py-2"
            placeholder="0"
          />
        </div>
        <div className="flex items-center gap-2">
          <input
            type="checkbox"
            id="download_pdf"
            checked={download_pdf}
            onChange={(e) => setDownload_pdf(e.target.checked)}
          />
          <label htmlFor="download_pdf">Download PDF</label>
        </div>
        <div>
          <label className="block text-sm text-gray-600 mb-1">Delay (segundos)</label>
          <input
            type="number"
            min={1}
            value={delay_seconds}
            onChange={(e) => setDelay_seconds(Number(e.target.value) || 1)}
            className="w-full border border-gray-300 rounded px-3 py-2"
          />
        </div>
        <div>
          <label className="block text-sm text-gray-600 mb-1">Timeout (segundos)</label>
          <input
            type="number"
            min={60}
            value={timeout}
            onChange={(e) => setTimeout(Number(e.target.value) || 300)}
            className="w-full border border-gray-300 rounded px-3 py-2"
          />
        </div>
        <div className="flex items-center gap-2">
          <input
            type="checkbox"
            id="is_active"
            checked={is_active}
            onChange={(e) => setIs_active(e.target.checked)}
          />
          <label htmlFor="is_active">Ativo</label>
        </div>
        {submitError && <p className="text-red-600 text-sm">{submitError}</p>}
        <div className="flex gap-2">
          <button
            type="submit"
            disabled={loading}
            className="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700 disabled:opacity-50"
          >
            {loading ? 'Salvando…' : 'Salvar'}
          </button>
          <button
            type="button"
            onClick={() => navigate('/configuracoes')}
            className="border border-gray-300 px-4 py-2 rounded hover:bg-gray-100"
          >
            Cancelar
          </button>
        </div>
      </form>
    </div>
  )
}
