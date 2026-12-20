import { rupees, showDate } from '../api'
import { Card, Row } from '../shared'

/** The worker's own money coming in. The lender never sees this list. */
export default function ReceivedCard({ received }) {
  return (
    <Card id="money-in" title="Money you received">
      <p className="big-amount">{rupees(received.total)}</p>
      <p className="hint">{received.count.toLocaleString('en-IN')} payments came in. The latest ones:</p>
      {received.latest.map(({ id, date, from, amount }) => (
        <Row key={id} label={`${showDate(date)}, ${from}`} value={<span className="good">+ {rupees(amount)}</span>} />
      ))}
    </Card>
  )
}
