import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider, useAuth } from './contexts/Auth'
import { OrgProvider } from './contexts/Org'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Configuracoes from './pages/Configuracoes'
import ConfigForm from './pages/ConfigForm'
import Execucao from './pages/Execucao'
import Relatorios from './pages/Relatorios'
import TesteBoxe from './pages/TesteBoxe'
import NFeConfiguracoes from './pages/nfe/Configuracoes'
import NFeConfigForm from './pages/nfe/ConfigForm'
import NFeExecucao from './pages/nfe/Execucao'
import NFeRelatorios from './pages/nfe/Relatorios'
import CTeConfiguracoes from './pages/cte/Configuracoes'
import CTeConfigForm from './pages/cte/ConfigForm'
import CTeExecucao from './pages/cte/Execucao'
import CTeRelatorios from './pages/cte/Relatorios'

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { session, loading } = useAuth()
  if (loading) return <div className="p-4">Carregando…</div>
  if (!session) return <Navigate to="/login" replace />
  return <>{children}</>
}

function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <Dashboard />
          </ProtectedRoute>
        }
      >
        <Route index element={<Navigate to="/configuracoes" replace />} />
        {/* NFS-e */}
        <Route path="configuracoes" element={<Configuracoes />} />
        <Route path="configuracoes/nova" element={<ConfigForm />} />
        <Route path="configuracoes/:id" element={<ConfigForm />} />
        <Route path="execucao" element={<Execucao />} />
        <Route path="relatorios" element={<Relatorios />} />
        <Route path="teste-boxe" element={<TesteBoxe />} />
        {/* NF-e / NFC-e */}
        <Route path="nfe/configuracoes" element={<NFeConfiguracoes />} />
        <Route path="nfe/configuracoes/nova" element={<NFeConfigForm />} />
        <Route path="nfe/configuracoes/:id" element={<NFeConfigForm />} />
        <Route path="nfe/execucao" element={<NFeExecucao />} />
        <Route path="nfe/relatorios" element={<NFeRelatorios />} />
        {/* CT-e */}
        <Route path="cte/configuracoes" element={<CTeConfiguracoes />} />
        <Route path="cte/configuracoes/nova" element={<CTeConfigForm />} />
        <Route path="cte/configuracoes/:id" element={<CTeConfigForm />} />
        <Route path="cte/execucao" element={<CTeExecucao />} />
        <Route path="cte/relatorios" element={<CTeRelatorios />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <OrgProvider>
          <AppRoutes />
        </OrgProvider>
      </AuthProvider>
    </BrowserRouter>
  )
}
