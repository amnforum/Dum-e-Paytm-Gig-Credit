import { Bike, ChevronRight, Clapperboard, LayoutDashboard } from 'lucide-react'
import { Choices, ErrorMessage } from './shared'

const ROLES = [
  { value: 'rahul', label: 'Rahul', Icon: Bike, title: 'As Rahul, a delivery rider', text: 'New here. Check his limit and apply for a loan.' },
  { value: 'sahana', label: 'Sahana', Icon: Clapperboard, title: 'As Sahana, a creator', text: 'Has a running loan. See her weekly amounts.' },
  { value: 'admin', label: 'Admin', Icon: LayoutDashboard, title: 'As the admin', text: 'See both accounts, their risk and how the AI decides.' },
]

/** One tap signs the visitor in as a dummy person or the admin. `demo` comes from App. */
export function DemoChoices({ demo }) {
  return (
    <div className="demo-choices">
      {ROLES.map(({ value, Icon, title, text }) => (
        <button type="button" key={value} disabled={demo.busy} onClick={() => demo.open(value)}>
          <Icon size={24} strokeWidth={1.6} />
          <span><strong>{title}</strong>{text}</span>
          <ChevronRight size={18} />
        </button>
      ))}
      <ErrorMessage>{demo.error}</ErrorMessage>
    </div>
  )
}

/** Shown on every page of a demo, to switch between the two sides of the same loan. */
export function DemoBar({ user, demo }) {
  if (!user?.demo_role) return null
  return (
    <div className="demo-bar">
      <div>
        <p><strong>Demo.</strong> These are your own copies, so try anything.</p>
        <Choices label="View the demo as" options={ROLES} value={user.demo_role} disabled={demo.busy} onChange={demo.open} />
        <ErrorMessage>{demo.error}</ErrorMessage>
      </div>
    </div>
  )
}
