import { useEffect, useState } from 'react'
import { Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import AdminLayout from './admin/AdminLayout'
import OverviewPage from './admin/OverviewPage'
import PartnersPage from './admin/PartnersPage'
import ProofPage from './admin/ProofPage'
import WorkerPage from './admin/WorkerPage'
import WorkersPage from './admin/WorkersPage'
import { api } from './api'
import { useAction } from './hooks'
import DatasetsPage from './studio/DatasetsPage'
import EvaluationPage from './studio/EvaluationPage'
import { isOwnComputer } from './studio/api'
import PipelinePage from './studio/PipelinePage'
import StudioPage from './studio/StudioPage'
import TryPage from './studio/TryPage'
import VersionsPage from './studio/VersionsPage'
import CreditPage from './worker/CreditPage'
import HomePage from './worker/HomePage'
import LoginPage from './worker/LoginPage'
import WorkerLayout from './worker/WorkerLayout'

export default function App() {
  const [session, setSession] = useState(null)
  const navigate = useNavigate()
  const { run, busy, error } = useAction()

  useEffect(() => {
    api.session().then(setSession, () => setSession({ user: null }))
  }, [])

  if (!session) return null
  const { user } = session
  const logout = async () => {
    await api.logout().catch(() => {})
    setSession({ user: null })
    navigate('/')
  }

  const demo = {
    busy,
    error,
    open: (role) => run(async () => {
      const opened = await api.openDemo(role)
      setSession(opened)
      navigate(opened.user.is_admin ? '/admin' : '/credit')
    }),
  }

  // Send everyone to the part of the portal that belongs to them.
  const ownPage = !user ? '/login' : user.is_admin ? '/admin' : '/credit'
  const only = (allowed, page) => (allowed ? page : <Navigate to={ownPage} replace />)

  return (
    <Routes>
      <Route element={<WorkerLayout user={user} onLogout={logout} demo={demo} />}>
        <Route index element={<HomePage user={user} demo={demo} />} />
        <Route path="login" element={only(!user, <LoginPage key="login" onLogin={setSession} demo={demo} />)} />
        <Route path="signup" element={only(!user, <LoginPage key="signup" isNew onLogin={setSession} demo={demo} />)} />
        <Route path="credit" element={only(user && !user.is_admin, <CreditPage key={user?.name} demoRole={user?.demo_role} />)} />
      </Route>
      <Route path="admin" element={only(user?.is_admin, <AdminLayout user={user} onLogout={logout} demo={demo} />)}>
        <Route index element={<OverviewPage />} />
        <Route path="workers" element={<WorkersPage />} />
        <Route path="workers/:workerId" element={<WorkerPage />} />
        <Route path="partners" element={<PartnersPage />} />
        <Route path="proof" element={<ProofPage />} />
        <Route path="studio" element={<StudioPage />}>
          <Route index element={<Navigate to="pipeline" replace />} />
          <Route path="pipeline" element={<PipelinePage />} />
          <Route path="datasets" element={<DatasetsPage />} />
          <Route path="evaluation" element={<EvaluationPage />} />
          <Route path="versions" element={<VersionsPage />} />
          {isOwnComputer && <Route path="try" element={<TryPage />} />}
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
