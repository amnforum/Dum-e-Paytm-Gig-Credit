import { rupees } from '../api'
import { Card, Row } from '../shared'

/** What next month may look like, so there are no surprises. */
export default function MonthlyGuide({ guide }) {
  const short = guide.left < 0
  return (
    <Card id="monthly-guide" title="Your next 30 days">
      <Row label="You may earn about" value={rupees(guide.expected)} />
      {guide.to_loan > 0 && <Row label="Loan, about" value={`− ${rupees(guide.to_loan)}`} />}
      <Row label="Your essential expenses" value={`− ${rupees(guide.living_cost)}`} />
      <div className="row total">
        <span>{short ? 'Expected gap' : 'Expected balance'}</span>
        <strong className={short ? 'bad' : 'good'}>{rupees(Math.abs(guide.left))}</strong>
      </div>
      <p className="hint">In a slow month you may earn about {rupees(guide.low)}. AutoPay then takes less.</p>
    </Card>
  )
}
