import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { supabase } from '../lib/supabase'
import { useAuth } from '../contexts/Auth'
import { useOrg } from '../contexts/Org'

type Config = {
  id: string
  company_id: string
  last_nsu: string | null
  delay_seconds: number
  timeout: number
  is_active: boolean
  companies: { name: string; cnpj: string } | { name: string; cnpj: string }[] | null
}

export default function Configuracoes() {
  const { session } = useAuth()
  const { currentOrgId } = useOrg()
  const [configs, setConfigs] = useState<Config[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!session) return
    async function load() {
      try {
        const { data, error: err } = await supabase
          .from('company_dfe_config')
          .select('id, company_id, last_nsu, delay_seconds, timeout, is_active, companies(name, cnpj, org_id)')
          .eq('dfe_type', 'nfse')
          .order('created_at', { ascending: false })
        if (err) throw err
        const list = (data || []) as (Config & { companies: { org_id?: string } | null })[]
        const filtered = currentOrgId
          ? list.filter((c) => (c.companies as { org_id?: string } | null)?.org_id === currentOrgId)
          : list
        setConfigs(filtered)
      } catch (e) {
        setError(e instanceof Error ? e.message : 'Erro ao carregar')
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [session, currentOrgId])

  async function handleDelete(id: string) {
    if (!confirm('Excluir esta configuração?')) return
    try {
      const { error: err } = await supabase.from('company_dfe_config').delete().eq('id', id)
      if (err) throw err
      setConfigs((c) => c.filter((x) => x.id !== id))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Erro ao excluir')
    }
  }

  if (loading) return <p className="text-gray-500">Carregando…</p>
  if (error) return <p className="text-red-600">{error}</p>

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-2xl font-semibold text-gray-800">Configurações NFS-e</h1>
        <Link
          to="/configuracoes/nova"
          className="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700"
        >
          Nova configuração
        </Link>
      </div>
      <div className="overflow-x-auto border border-gray-200 rounded">
        <table className="w-full text-sm">
          <thead className="bg-gray-100">
            <tr>
              <th className="text-left p-2">Empresa</th>
              <th className="text-left p-2">CNPJ</th>
              <th className="text-left p-2">Last NSU</th>
              <th className="text-left p-2">Delay (s)</th>
              <th className="text-left p-2">Timeout</th>
              <th className="text-left p-2">Ativo</th>
              <th className="text-left p-2">Ações</th>
            </tr>
          </thead>
          <tbody>
            {configs.length === 0 && (
              <tr><td colSpan={7} className="p-4 text-gray-500">Nenhuma configuração.</td></tr>
            )}
            {configs.map((c) => (
              <tr key={c.id} className="border-t border-gray-100">
                <td className="p-2">{(c.companies as { name?: string })?.name ?? '-'}</td>
                <td className="p-2">{(c.companies as { cnpj?: string })?.cnpj ?? '-'}</td>
                <td className="p-2">{c.last_nsu ?? '-'}</td>
                <td className="p-2">{c.delay_seconds}</td>
                <td className="p-2">{c.timeout}</td>
                <td className="p-2">{c.is_active ? 'Sim' : 'Não'}</td>
                <td className="p-2">
                  <Link to={`/configuracoes/${c.id}`} className="text-blue-600 hover:underline mr-2">Editar</Link>
                  <button
                    onClick={() => handleDelete(c.id)}
                    className="text-red-600 hover:underline"
                  >
                    Excluir
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
