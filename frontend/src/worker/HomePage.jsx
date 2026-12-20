import {
  BadgeIndianRupee, Bike, CarFront, Clapperboard, FileCheck2, Laptop, LayoutGrid, Lightbulb, SatelliteDish, ShieldCheck,
  Smartphone, CalendarClock, Umbrella, Wrench,
} from 'lucide-react'
import { Link, useOutletContext } from 'react-router-dom'
import { DemoChoices } from '../demo'
import { Card, Row } from '../shared'

const BILLS = [
  [Smartphone, 'Mobile Recharge/Bill'], [Lightbulb, 'Electricity Bill'], [CarFront, 'FASTag Recharge'],
  [SatelliteDish, 'DTH Recharge'], [ShieldCheck, 'Insurance Premium'], [LayoutGrid, 'View All Products'],
]
const WORK_TYPES = [
  [Bike, 'Delivery and rides', 'Paid daily'], [Wrench, 'Home services', 'Paid weekly'],
  [Laptop, 'Freelancers', 'Paid per project'], [Clapperboard, 'Creators', 'Paid monthly or per deal'],
]
const BENEFITS = [
  [FileCheck2, 'No salary slip', 'Your payment history from any bank or UPI app becomes your work portfolio.'],
  [CalendarClock, 'Weekly, not a fixed EMI', 'Once a week, AutoPay takes an amount that fits what you earned. You know it a day before.'],
  [Umbrella, 'Flexible by design', 'When you earn less, the amount is lower. In a week without earnings, it is ₹0.'],
]

export default function HomePage({ user, demo }) {
  const showNotInPrototype = useOutletContext()
  return (
    <>
      <section className="hero">
        <div>
          <h1>Credit that moves with your income</h1>
          <p>It proves what you earn, finds a loan that fits you, and repays it in weekly amounts that follow your earnings. For delivery partners, freelancers, creators and everyone who earns without a salary.</p>
          <Link className="primary" to={user?.is_admin ? '/admin' : '/credit'}>
            <BadgeIndianRupee size={20} /> {user?.is_admin ? 'Open admin portal' : 'Check your limit'}
          </Link>
        </div>
        <Card className="hero-example">
          <span className="hint">Example, one ₹8,500 loan in different weeks</span>
          <Row label="Higher-income week, earned ₹8,346" value="₹2,200 to loan" />
          <Row label="Usual week, earned ₹4,173" value="₹1,251 to loan" />
          <Row label="Week off, earned ₹0" value="₹0 to loan" />
        </Card>
      </section>

      {!user && (
        <Card title="Try the demo" action={<span className="hint">No sign-up, no password</span>}>
          <DemoChoices demo={demo} />
        </Card>
      )}

      <Card title="Who it is for">
        <div className="shortcuts work-types">
          {WORK_TYPES.map(([Icon, name, sources]) => (
            <div key={name}><Icon size={32} strokeWidth={1.4} /><strong>{name}</strong><span>{sources}</span></div>
          ))}
        </div>
      </Card>

      <Card title="Recharges & Bill Payments">
        <div className="shortcuts">
          {BILLS.map(([Icon, name]) => (
            <button key={name} onClick={showNotInPrototype}><Icon size={32} strokeWidth={1.4} />{name}</button>
          ))}
        </div>
      </Card>

      <div className="thirds">
        {BENEFITS.map(([Icon, title, text]) => (
          <Card key={title}>
            <Icon size={28} strokeWidth={1.5} className="card-icon" />
            <h2>{title}</h2>
            <p>{text}</p>
          </Card>
        ))}
      </div>
    </>
  )
}
