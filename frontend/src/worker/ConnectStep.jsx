import { BadgeCheck, Check } from 'lucide-react'
import { api } from '../api'
import Banker from '../banker/Banker'
import { CONNECT_TOUR, NEW_HERE, WELCOME } from '../banker/lines'
import { Card } from '../shared'
import HistoryCard from './HistoryCard'

const WE_READ = ['Who paid you for work, and how often', 'What you spend on living, as a total', 'The last 6 months only']
const YOU_GET = ['A work portfolio that proves your income', 'An amount that is safe for you', 'A weekly payment that follows your earnings']

export default function ConnectStep({ credit, setCredit, run, busy, banker }) {
  const { history } = credit
  return (
    <>
      <Banker {...banker(history ? WELCOME : NEW_HERE)} tour={CONNECT_TOUR} />
      <div className="thirds">
        <HistoryCard {...{ history, setCredit, run, busy }} />
        <Card id="what-we-read" title="What we read">
          <ul className="checks">{WE_READ.map((item) => <li key={item}><Check size={18} />{item}</li>)}</ul>
        </Card>
        <Card id="what-you-get" title="What you get">
          <ul className="checks">{YOU_GET.map((item) => <li key={item}><BadgeCheck size={18} />{item}</li>)}</ul>
        </Card>
      </div>
      {history && (
        <Card>
          <p>The lender never sees your payments. It sees only a summary, and only if you apply.</p>
          <button className="primary" disabled={busy} onClick={() => run(async () => setCredit(await api.checkIncome()))}>
            {busy ? 'Reading your history…' : 'I agree, check my limit'}
          </button>
        </Card>
      )}
    </>
  )
}
