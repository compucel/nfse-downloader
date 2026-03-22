import { createContext, useContext, useEffect, useState } from 'react'
import { supabase } from '../lib/supabase'
import { useAuth } from './Auth'

type Org = { id: string; name: string }

const OrgContext = createContext<{
  orgs: Org[]
  currentOrgId: string | null
  setCurrentOrgId: (id: string | null) => void
  loading: boolean
}>({ orgs: [], currentOrgId: null, setCurrentOrgId: () => {}, loading: true })

export function OrgProvider({ children }: { children: React.ReactNode }) {
  const { session } = useAuth()
  const [orgs, setOrgs] = useState<Org[]>([])
  const [currentOrgId, setCurrentOrgIdState] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!session?.user?.id) {
      setOrgs([])
      setCurrentOrgIdState(null)
      setLoading(false)
      return
    }
    async function load() {
      const userId = session?.user?.id
      if (!userId) return
      const { data: memberships } = await supabase
        .from('memberships')
        .select('org_id')
        .eq('user_id', userId)
      const orgIds = [...new Set((memberships || []).map((m) => m.org_id))]
      if (orgIds.length === 0) {
        setOrgs([])
        setCurrentOrgIdState(null)
        setLoading(false)
        return
      }
      const { data: orgList } = await supabase
        .from('organizations')
        .select('id, name')
        .in('id', orgIds)
      const list = (orgList || []) as Org[]
      setOrgs(list)
      setCurrentOrgIdState(list[0]?.id ?? null)
    }
    load().finally(() => setLoading(false))
  }, [session?.user?.id])

  function setCurrentOrgId(id: string | null) {
    setCurrentOrgIdState(id)
  }

  return (
    <OrgContext.Provider value={{ orgs, currentOrgId, setCurrentOrgId, loading }}>
      {children}
    </OrgContext.Provider>
  )
}

export function useOrg() {
  return useContext(OrgContext)
}
