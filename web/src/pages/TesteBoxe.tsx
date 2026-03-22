import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../contexts/Auth'
import { useOrg } from '../contexts/Org'
import {
  getConfigs,
  getBoxeTestSetup,
  runBoxeTestUpload,
  validateBoxeToken,
  validateBoxeKey,
  type BoxeTestSetup,
} from '../lib/api'

type Config = { id: string; company_id: string; companies: { name: string } | null }

export default function TesteBoxe() {
  const { session } = useAuth()
  const { currentOrgId } = useOrg()
  const [configs, setConfigs] = useState<Config[]>([])
  const [selectedConfigId, setSelectedConfigId] = useState('')
  const [setup, setSetup] = useState<BoxeTestSetup | null>(null)
  const [setupLoading, setSetupLoading] = useState(false)
  const [selectedStoragePath, setSelectedStoragePath] = useState('')
  const [uploading, setUploading] = useState(false)
  const [uploadResult, setUploadResult] = useState<Record<string, unknown> | null>(null)
  const [error, setError] = useState('')

  // Campos dos dados necessários (informados na interface)
  const [clientId, setClientId] = useState('')
  const [clientSecret, setClientSecret] = useState('')
  const [integrationKey, setIntegrationKey] = useState('')
  const [xIntegrationKey, setXIntegrationKey] = useState('')
  const [boxeAtivo, setBoxeAtivo] = useState(true)
  const [validatingToken, setValidatingToken] = useState(false)
  const [validatingKey, setValidatingKey] = useState(false)
  const [validationResult, setValidationResult] = useState<{ type: 'token' | 'key'; ok: boolean; message?: string; data?: unknown } | null>(null)

  const token = session?.access_token

  useEffect(() => {
    if (!token) return
    getConfigs(token, currentOrgId).then(setConfigs).catch(() => setConfigs([]))
  }, [token, currentOrgId])

  useEffect(() => {
    if (!token || !selectedConfigId) {
      setSetup(null)
      setSelectedStoragePath('')
      return
    }
    setSetupLoading(true)
    setError('')
    getBoxeTestSetup(selectedConfigId, token)
      .then((data) => {
        setSetup(data)
        setSelectedStoragePath('')
      })
      .catch((e) => {
        setError(e instanceof Error ? e.message : 'Erro ao carregar')
        setSetup(null)
      })
      .finally(() => setSetupLoading(false))
  }, [token, selectedConfigId])

  async function handleValidateToken() {
    if (!token || !clientId.trim() || !clientSecret.trim()) return
    setError('')
    setValidationResult(null)
    setValidatingToken(true)
    try {
      await validateBoxeToken(clientId.trim(), clientSecret.trim(), token)
      setValidationResult({ type: 'token', ok: true, message: 'Conexão OAuth validada com sucesso.' })
    } catch (e) {
      setValidationResult({
        type: 'token',
        ok: false,
        message: e instanceof Error ? e.message : 'Falha ao validar',
      })
    } finally {
      setValidatingToken(false)
    }
  }

  async function handleValidateKey() {
    if (!token || !clientId.trim() || !clientSecret.trim() || !xIntegrationKey.trim()) return
    setError('')
    setValidationResult(null)
    setValidatingKey(true)
    try {
      const res = await validateBoxeKey(
        clientId.trim(),
        clientSecret.trim(),
        xIntegrationKey.trim(),
        token
      )
      const data = (res as { data?: unknown })?.data
      setValidationResult({
        type: 'key',
        ok: true,
        message: 'Chave do contador validada.',
        data,
      })
    } catch (e) {
      setValidationResult({
        type: 'key',
        ok: false,
        message: e instanceof Error ? e.message : 'Falha ao validar chave',
      })
    } finally {
      setValidatingKey(false)
    }
  }

  async function handleRunTest() {
    if (!token || !selectedConfigId || !selectedStoragePath || !setup) return
    setError('')
    setUploadResult(null)
    setUploading(true)
    try {
      const credentials =
        clientId.trim() || clientSecret.trim() || integrationKey.trim() || xIntegrationKey.trim()
          ? {
              client_id: clientId.trim() || undefined,
              client_secret: clientSecret.trim() || undefined,
              integration_key: integrationKey.trim() || undefined,
              x_integration_key: xIntegrationKey.trim() || undefined,
            }
          : undefined
      const result = await runBoxeTestUpload(selectedConfigId, selectedStoragePath, token, {
        check_status: true,
        boxe: boxeAtivo,
        credentials,
      })
      setUploadResult(result as Record<string, unknown>)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Erro ao executar teste')
    } finally {
      setUploading(false)
    }
  }

  return (
    <div>
      <h1 className="text-2xl font-semibold text-gray-800 mb-4">
        Teste de upload NFS-e para BOX-e (Domínio)
      </h1>
      <p className="text-gray-600 mb-6 text-sm">
        Selecione uma configuração para ver os dados necessários e a lista de arquivos.
        Escolha um arquivo e execute o teste de envio para a API Domínio com BOX-e ativo.
      </p>

      <div className="space-y-6 max-w-3xl">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Configuração</label>
          <select
            value={selectedConfigId}
            onChange={(e) => setSelectedConfigId(e.target.value)}
            className="w-full border border-gray-300 rounded px-3 py-2 bg-white"
          >
            <option value="">Selecione uma configuração</option>
            {configs.map((c) => (
              <option key={c.id} value={c.id}>
                {(c.companies as { name?: string })?.name ?? c.id}
              </option>
            ))}
          </select>
        </div>

        {configs.length === 0 && (
          <p className="text-amber-700 bg-amber-50 border border-amber-200 rounded px-3 py-2 text-sm">
            Nenhuma configuração ativa. Crie uma em{' '}
            <Link to="/configuracoes" className="text-blue-600 hover:underline">
              Configurações
            </Link>
            .
          </p>
        )}

        {setupLoading && <p className="text-gray-500">Carregando dados e arquivos…</p>}

        {error && (
          <p className="text-red-600 bg-red-50 border border-red-200 rounded px-3 py-2">{error}</p>
        )}

        {setup && !setupLoading && (
          <>
            <section className="border border-gray-200 rounded p-4 bg-gray-50">
              <h2 className="text-lg font-medium text-gray-800 mb-2">Cliente do teste</h2>
              <p className="text-sm text-gray-600">
                <strong>Empresa:</strong> {setup.config.company_name ?? '-'}
                <br />
                <strong>CNPJ:</strong> {setup.config.company_cnpj ?? '-'}
              </p>
            </section>

            <section className="border border-gray-200 rounded p-4 bg-gray-50">
              <h2 className="text-lg font-medium text-gray-800 mb-2">Dados necessários</h2>
              <p className="text-sm text-gray-500 mb-3">
                Informe as credenciais Domínio (ou use as configuradas no servidor). Use os botões para validar as conexões antes do teste.
              </p>
              <div className="grid gap-3 max-w-xl">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Client ID OAuth</label>
                  <input
                    type="text"
                    value={clientId}
                    onChange={(e) => setClientId(e.target.value)}
                    placeholder="Domínio/Thomson (api.dominio@tr.com)"
                    className="w-full border border-gray-300 rounded px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Client Secret OAuth</label>
                  <input
                    type="password"
                    value={clientSecret}
                    onChange={(e) => setClientSecret(e.target.value)}
                    placeholder="Domínio/Thomson"
                    className="w-full border border-gray-300 rounded px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Chave do contador (x-integration-key) ou integrationKey</label>
                  <input
                    type="password"
                    value={xIntegrationKey}
                    onChange={(e) => setXIntegrationKey(e.target.value)}
                    placeholder="Escritório de contabilidade do cliente"
                    className="w-full border border-gray-300 rounded px-3 py-2 text-sm mb-1"
                  />
                  <input
                    type="password"
                    value={integrationKey}
                    onChange={(e) => setIntegrationKey(e.target.value)}
                    placeholder="Ou integrationKey já gerada"
                    className="w-full border border-gray-300 rounded px-3 py-2 text-sm"
                  />
                </div>
                <div className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    id="boxe-ativo"
                    checked={boxeAtivo}
                    onChange={(e) => setBoxeAtivo(e.target.checked)}
                    className="rounded"
                  />
                  <label htmlFor="boxe-ativo" className="text-sm text-gray-700">
                    Módulo BOX-e ativo para o cliente (Escritório Domínio / contrato)
                  </label>
                </div>
                <div className="flex flex-wrap gap-2 pt-2">
                  <button
                    type="button"
                    onClick={handleValidateToken}
                    disabled={validatingToken || !clientId.trim() || !clientSecret.trim()}
                    className="bg-gray-600 text-white px-3 py-2 rounded text-sm hover:bg-gray-700 disabled:opacity-50"
                  >
                    {validatingToken ? 'Validando…' : 'Validar conexão OAuth'}
                  </button>
                  <button
                    type="button"
                    onClick={handleValidateKey}
                    disabled={validatingKey || !clientId.trim() || !clientSecret.trim() || !xIntegrationKey.trim()}
                    className="bg-gray-600 text-white px-3 py-2 rounded text-sm hover:bg-gray-700 disabled:opacity-50"
                  >
                    {validatingKey ? 'Validando…' : 'Validar chave do contador'}
                  </button>
                </div>
                {validationResult && (
                  <div
                    className={`rounded px-3 py-2 text-sm ${
                      validationResult.ok ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
                    }`}
                  >
                    {validationResult.message}
                    {validationResult.data != null && (
                      <pre className="mt-2 text-xs overflow-auto max-h-24 bg-white/50 p-2 rounded">
                        {JSON.stringify(validationResult.data, null, 2)}
                      </pre>
                    )}
                  </div>
                )}
              </div>
            </section>

            <section className="border border-gray-200 rounded p-4">
              <h2 className="text-lg font-medium text-gray-800 mb-2">Arquivos da configuração</h2>
              <p className="text-sm text-gray-500 mb-3">
                Selecione um arquivo XML para enviar no teste de upload para o BOX-e.
              </p>
              {setup.files.length === 0 ? (
                <p className="text-gray-500 text-sm">
                  Nenhum arquivo XML encontrado. Execute um download em{' '}
                  <Link to="/execucao" className="text-blue-600 hover:underline">
                    Execução
                  </Link>{' '}
                  para esta configuração.
                </p>
              ) : (
                <div className="overflow-x-auto border border-gray-200 rounded">
                  <table className="w-full text-sm">
                    <thead className="bg-gray-100">
                      <tr>
                        <th className="text-left p-2 w-8"></th>
                        <th className="text-left p-2">Número</th>
                        <th className="text-left p-2">Emissão</th>
                        <th className="text-left p-2">Valor</th>
                        <th className="text-left p-2">NSU</th>
                      </tr>
                    </thead>
                    <tbody>
                      {setup.files.map((f) => (
                        <tr
                          key={f.id}
                          className={`border-t border-gray-100 cursor-pointer ${
                            selectedStoragePath === f.storage_path ? 'bg-blue-50' : 'hover:bg-gray-50'
                          }`}
                          onClick={() => setSelectedStoragePath(f.storage_path)}
                        >
                          <td className="p-2">
                            <input
                              type="radio"
                              name="file"
                              checked={selectedStoragePath === f.storage_path}
                              onChange={() => setSelectedStoragePath(f.storage_path)}
                              className="cursor-pointer"
                            />
                          </td>
                          <td className="p-2">{f.nfse_number ?? '-'}</td>
                          <td className="p-2">{f.emission_date ?? '-'}</td>
                          <td className="p-2">
                            {f.value != null ? Number(f.value).toFixed(2) : '-'}
                          </td>
                          <td className="p-2">{f.nsu ?? '-'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              <div className="mt-4 flex items-center gap-3">
                <button
                  onClick={handleRunTest}
                  disabled={uploading || setup.files.length === 0 || !selectedStoragePath}
                  className="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {uploading ? 'Enviando…' : 'Executar teste de upload'}
                </button>
                {!selectedStoragePath && setup.files.length > 0 && (
                  <span className="text-sm text-gray-500">Selecione um arquivo acima.</span>
                )}
              </div>
            </section>

            {uploadResult && (
              <section className="border border-green-200 rounded p-4 bg-green-50">
                <h2 className="text-lg font-medium text-gray-800 mb-2">Resultado do teste</h2>
                {uploadResult.status_error && (
                  <p className="text-amber-700 text-sm mb-2">
                    Status: {String(uploadResult.status_error)}
                  </p>
                )}
                {uploadResult.batch_id && (
                  <p className="text-sm text-gray-700 mb-2">
                    <strong>ID do lote:</strong> {String(uploadResult.batch_id)}
                  </p>
                )}
                {uploadResult.status_response && (
                  <pre className="text-xs bg-white p-2 rounded border overflow-auto max-h-40">
                    {JSON.stringify(uploadResult.status_response, null, 2)}
                  </pre>
                )}
                <pre className="text-xs bg-white p-2 rounded border overflow-auto max-h-32 mt-2">
                  {JSON.stringify(uploadResult.batch_response, null, 2)}
                </pre>
              </section>
            )}
          </>
        )}
      </div>
    </div>
  )
}
