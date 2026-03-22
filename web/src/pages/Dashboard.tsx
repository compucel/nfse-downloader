import { Outlet, Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../contexts/Auth'
import { useOrg } from '../contexts/Org'
import { supabase } from '../lib/supabase'

export default function Dashboard() {
  const { session } = useAuth()
  const { orgs, currentOrgId, setCurrentOrgId } = useOrg()
  const navigate = useNavigate()

  async function handleLogout() {
    await supabase.auth.signOut()
    navigate('/login', { replace: true })
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <nav className="bg-white border-b border-gray-200 px-4 py-2 flex items-center justify-between flex-wrap gap-2">
        <div className="flex gap-4 items-center flex-wrap">
          <Link to="/configuracoes" className="text-gray-700 hover:text-blue-600">Configurações</Link>
          <Link to="/execucao" className="text-gray-700 hover:text-blue-600">Execução</Link>
          <Link to="/relatorios" className="text-gray-700 hover:text-blue-600">Relatórios</Link>
          <Link to="/teste-boxe" className="text-gray-700 hover:text-blue-600">Teste BOX-e</Link>
          {orgs.length > 1 && (
            <select
              value={currentOrgId ?? ''}
              onChange={(e) => setCurrentOrgId(e.target.value || null)}
              className="text-sm border border-gray-300 rounded px-2 py-1"
            >
              {orgs.map((o) => (
                <option key={o.id} value={o.id}>{o.name}</option>
              ))}
            </select>
          )}
        </div>
        <div className="flex items-center gap-2">
          <span className="text-sm text-gray-500">{session?.user?.email}</span>
          <button onClick={handleLogout} className="text-sm text-red-600 hover:underline">Sair</button>
        </div>
      </nav>
      <main className="p-4 max-w-6xl mx-auto">
        <Outlet />
      </main>
    </div>
  )
}
