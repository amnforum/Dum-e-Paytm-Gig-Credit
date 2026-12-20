import { ArrowRight, Bike, Clapperboard } from 'lucide-react'
import { rupees } from '../api'
import { Choices } from '../shared'

const JUMPS = [{ value: 'connect', label: 'Fresh start' }, { value: 'limit', label: 'His limit' }, { value: 'loan', label: 'Loan running' }]
const PEOPLE = {
  rahul: {
    Icon: Bike,
    about: 'rides for Uber and Rapido. He is paid almost every day, but he has no salary slip to show a bank. His payments already come to Paytm, so he opens Gig Credit.',
  },
  sahana: {
    Icon: Clapperboard,
    about: 'is a creator. Brands pay her now and then, so a fixed EMI does not fit her. She already has a loan here.',
  },
}

/** For visitors of the demo: who this is, what just happened, and what to do next. */
export default function DemoStory({ role, stage, credit, busy, onJump }) {
  const { Icon, about } = PEOPLE[role]
  const [now, next] = tell(stage, credit)
  return (
    <section className="story" aria-label="About this demo">
      <span className="story-icon"><Icon size={26} strokeWidth={1.7} /></span>
      <div>
        <p><strong>{credit.name}, {credit.city}</strong> {stage === 'connect' || role === 'sahana' ? about : ''} {now}</p>
        <p className="story-next"><ArrowRight size={16} /> {next}</p>
      </div>
      {role === 'rahul' && (
        <div className="story-jumps">
          <span className="hint">{busy ? 'Getting it ready…' : 'Jump to'}</span>
          <Choices label="Jump to a part of the story" options={JUMPS} value={stage} disabled={busy} onChange={onJump} />
        </div>
      )}
    </section>
  )
}

function tell(stage, { history, received, profile, loan, debits }) {
  if (stage === 'connect') {
    return history
      ? [`${rupees(received.total)} came in over the last 6 months.`, 'Press “I agree, check my limit”.']
      : ['', 'Add a statement to begin.']
  }
  if (stage === 'limit') {
    return profile.safe_limit
      ? [`earns about ${rupees(profile.monthly_income)} a month and needs ${rupees(profile.monthly_living_cost)} to live. A loan of up to ${rupees(profile.safe_limit)} fits.`,
        'Move the amount to see how each loan fits, then apply.']
      : ['does not have a limit yet.', 'See the work score for what can raise it.']
  }
  if (!loan.remaining) return [`has repaid all ${rupees(loan.due)}.`, 'Check a new limit.']
  const paid = debits.filter(({ status, amount }) => amount > 0 && status.startsWith('paid'))
  if (!debits.length) {
    return [`got ${rupees(loan.amount)} in the bank account. ${rupees(loan.due)} is to be repaid, with no fixed EMI.`,
      'Choose a kind of week below and see what AutoPay takes.']
  }
  return [`${paid.length ? `has made ${paid.length} weekly payment${paid.length > 1 ? 's' : ''}. ` : ''}${rupees(loan.remaining)} of ${rupees(loan.due)} is left.`,
    'Try a good week, then a week with no work. Compare the amounts.']
}
