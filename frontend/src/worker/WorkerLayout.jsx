import { ChevronDown } from 'lucide-react'
import { useEffect, useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { DemoBar } from '../demo'
import { Header } from '../shared'

const MENUS = ['Recharge & Bills', 'Ticket Booking', 'Payments & Services', 'Paytm for Business']

export default function WorkerLayout({ user, onLogout, demo }) {
  const [notice, setNotice] = useState('')
  const showNotInPrototype = () => setNotice('This part is not in the prototype. Try Gig Credit.')

  useEffect(() => {
    const timer = setTimeout(() => setNotice(''), 3500)
    return () => clearTimeout(timer)
  }, [notice])

  return (
    <>
      <Header user={user} onLogout={onLogout} home="/">
        <nav className="menus">
          <NavLink to="/credit">Gig Credit</NavLink>
          {MENUS.map((name) => (
            <button key={name} onClick={showNotInPrototype}>{name} <ChevronDown size={14} /></button>
          ))}
        </nav>
      </Header>
      <DemoBar user={user} demo={demo} />
      <main className="page"><Outlet context={showNotInPrototype} /></main>
      <footer>
        Hackathon prototype, not an official Paytm website. The dummy people, bank and lender are simulated.
      </footer>
      {notice && <p className="toast" role="status">{notice}</p>}
    </>
  )
}
