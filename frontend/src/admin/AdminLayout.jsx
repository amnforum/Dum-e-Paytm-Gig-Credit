import { ChartNoAxesCombined, FlaskConical, Handshake, LayoutDashboard, UsersRound } from 'lucide-react'
import { NavLink, Outlet } from 'react-router-dom'
import { DemoBar } from '../demo'
import { Header } from '../shared'

const PAGES = [
  ['/admin', LayoutDashboard, 'Overview'], ['/admin/workers', UsersRound, 'Gig workers'],
  ['/admin/partners', Handshake, 'Partners'], ['/admin/proof', ChartNoAxesCombined, 'Proof test'],
]
// The Model Studio trains models, so it runs only on your own computer.
if (['localhost', '127.0.0.1'].includes(window.location.hostname)) PAGES.push(['/admin/studio', FlaskConical, 'Model Studio'])

export default function AdminLayout({ user, onLogout, demo }) {
  return (
    <>
      <Header user={user} onLogout={onLogout} home="/admin"><span className="portal-name">Gig Credit Admin</span></Header>
      <DemoBar user={user} demo={demo} />
      <div className="admin">
        <nav className="side-menu">
          {PAGES.map(([path, Icon, name]) => (
            <NavLink key={path} to={path} end={path === '/admin'}><Icon size={18} />{name}</NavLink>
          ))}
        </nav>
        <main>
          <Outlet />
          <footer>Hackathon prototype. The dummy people, bank and lender are simulated. The engine is real.</footer>
        </main>
      </div>
    </>
  )
}
