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
        <Route path="configuracoes" element={<Configuracoes />} />
        <Route path="configuracoes/nova" element={<ConfigForm />} />
        <Route path="configuracoes/:id" element={<ConfigForm />} />
        <Route path="execucao" element={<Execucao />} />
        <Route path="relatorios" element={<Relatorios />} />
        <Route path="teste-boxe" element={<TesteBoxe />} />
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
