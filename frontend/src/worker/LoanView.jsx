import { CalendarClock, MessageCircleQuestion, Mic } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, rupees, showDate } from '../api'
import Banker from '../banker/Banker'
import { APPROVED, careLine, debitMood, loanTour } from '../banker/lines'
import { canListen, listen } from '../banker/speech'
import { Card, Row, Table } from '../shared'
import MonthlyGuide from './MonthlyGuide'
import ProgressChart from './ProgressChart'

const RECENT = 10
const STATUS = {
  announced: ['Tomorrow', ''], paid: ['Paid by AutoPay', 'good'], paid_by_worker: ['Paid by you', 'good'],
  nothing_due: ['Nothing due', ''], skipped: ['Skipped', ''], waiting: ['Ready to pay', ''],
  missed: ['Not received', 'bad'], failed: ['Not completed', 'bad'],
}

export default function LoanView({ credit, setCredit, run, busy, banker, onNewLoan, isDemo }) {
  const { loan, debits, terms, guide } = credit
  const latest = debits.at(-1)
  const [answer, setAnswer] = useState(null)
  const [showAll, setShowAll] = useState(false)
  useEffect(() => setAnswer(null), [latest?.id, latest?.status])

  const change = (action) => run(async () => setCredit(await action()))
  const isOpen = loan.remaining > 0
  const care = isOpen && careLine(loan.care_step)
  const line = answer ? { mood: 'neutral', message: answer }
    : care || (latest ? { mood: debitMood(latest.reason), message: latest.message } : APPROVED)

  return (
    <>
      <Banker {...banker(line)} tour={latest && isOpen && guide ? loanTour(credit) : undefined} />
      <div className="two-columns">
        <div className="stack">
          {isOpen && isDemo && <NextWeek {...{ busy, change }} />}
          {isOpen && <ThisWeek {...{ latest, loan, busy, change }} />}
          {latest && <Question {...{ run, busy, setAnswer }} />}
          {latest && (
            <Card id="progress" title="Your progress">
              <ProgressChart loan={loan} debits={debits} days={terms.weeks * 7} />
            </Card>
          )}
        </div>

        <div className="stack">
          <Card>
            <div className="limit">
              <span>Left to repay</span>
              <strong>{rupees(loan.remaining)}</strong>
              <progress value={loan.due - loan.remaining} max={loan.due} aria-label="Loan repaid" />
              <span>{rupees(loan.due - loan.remaining)} of {rupees(loan.due)} repaid</span>
            </div>
            <Row label="Loan amount" value={rupees(loan.amount)} />
            <Row label="Bank balance" value={rupees(credit.balance)} />
            {isOpen && <Row label="AutoPay maximum at a time" value={rupees(loan.most_per_debit)} />}
            {isOpen ? (
              <div className="buttons">
                {(loan.autopay_on || !latest) && (
                  <button className="link" disabled={busy} onClick={() => change(() => api.setAutoPay(!loan.autopay_on))}>
                    {loan.autopay_on ? 'Turn AutoPay off' : 'Turn AutoPay on'}
                  </button>
                )}
                <button className="link" disabled={busy || credit.balance < loan.remaining}
                  onClick={() => change(() => api.payNow(loan.remaining))}>
                  Pay everything now
                </button>
              </div>
            ) : <button className="primary" onClick={onNewLoan}>Check a new limit</button>}
          </Card>
          {isOpen && guide && <MonthlyGuide guide={guide} />}
        </div>
      </div>

      {latest && (
        <Card
          title="Weekly payments"
          action={debits.length > RECENT && (
            <button className="link" onClick={() => setShowAll(!showAll)}>{showAll ? 'Show less' : 'View All'}</button>
          )}
        >
          <Table head={['Week', 'Date', 'You earned', 'To loan', 'Status', 'Left to repay']}>
            {debits.slice(showAll ? 0 : -RECENT).reverse().map((debit) => (
              <tr key={debit.id}>
                <th scope="row">{debit.week}</th>
                <td>{showDate(debit.date)}</td>
                <td>{rupees(debit.income)}</td>
                <td>{rupees(debit.amount)}</td>
                <td><span className={`tag ${STATUS[debit.status][1]}`}>{STATUS[debit.status][0]}</span></td>
                <td>{rupees(debit.remaining)}</td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
    </>
  )
}

const WEEKS = [['normal', 'Usual week'], ['good_week', 'Good week'], ['bad_week', 'Slow week'], ['income_stops', 'No work']]

/** Only in the demo, where nobody can wait a real week. */
function NextWeek({ busy, change }) {
  return (
    <Card id="next-week" title="Let a week pass" action={<span className="tag">Demo</span>}>
      <p>What kind of week comes next? The payment below changes with it.</p>
      <div className="buttons">
        {WEEKS.map(([scenario, label]) => (
          <button key={scenario} className="secondary small" disabled={busy} onClick={() => change(() => api.nextDemoWeek(scenario))}>{label}</button>
        ))}
      </div>
    </Card>
  )
}

/** The coming payment, and what the worker can do about it. */
function ThisWeek({ latest, loan, busy, change }) {
  if (!latest) {
    return (
      <Card id="this-week" title="Loan approved">
        <p>
          There is no fixed EMI. Once a week we look at what you earned and choose an amount that fits. We tell you a
          day before, and your bank then pays the lender.
        </p>
      </Card>
    )
  }
  const isWaiting = latest.status === 'waiting'
  const canSkip = (latest.status === 'announced' || isWaiting) && loan.skips_left > 0
  return (
    <Card id="this-week" title={latest.status === 'announced' ? `Tomorrow, ${showDate(latest.date)}` : `Week ${latest.week}, ${showDate(latest.date)}`}
      action={<span className={`tag ${STATUS[latest.status][1]}`}>{STATUS[latest.status][0]}</span>}>
      <output className="big-amount">{rupees(latest.amount)} to your loan</output>
      <div className="week-split">
        <div><span>You earned</span><strong>{rupees(latest.income)}</strong></div>
        <div><span>To your loan</span><strong>{rupees(latest.amount)}</strong></div>
        <div><span>You keep</span><strong className="good">{rupees(Math.max(latest.income - latest.amount, 0))}</strong></div>
      </div>
      <div className="buttons">
        {['waiting', 'missed', 'failed'].includes(latest.status) && latest.amount > 0 && (
          <button className="primary small" disabled={busy} onClick={() => change(() => api.payNow(latest.amount))}>
            Pay {rupees(latest.amount)} now
          </button>
        )}
        {!loan.autopay_on && (
          <button className="secondary small" disabled={busy} onClick={() => change(() => api.setAutoPay(true))}>
            <CalendarClock size={16} /> Turn AutoPay on
          </button>
        )}
        {canSkip && (
          <button className="secondary small" disabled={busy} onClick={() => change(api.skipWeek)}>
            Skip this week ({loan.skips_left} left)
          </button>
        )}
      </div>
    </Card>
  )
}

function Question({ run, busy, setAnswer }) {
  const [question, setQuestion] = useState('')
  const ask = (event) => {
    event.preventDefault()
    run(async () => setAnswer(await api.ask(question)))
  }
  return (
    <Card>
      <form className="ask" onSubmit={ask}>
        <input value={question} onChange={(event) => setQuestion(event.target.value)} aria-label="Your question"
          placeholder="इस हफ़्ते इतनी रकम क्यों?" />
        {canListen && (
          <button type="button" className="secondary" disabled={busy} aria-label="Speak your question"
            onClick={() => run(async () => setQuestion(await listen()))}>
            <Mic size={18} />
          </button>
        )}
        <button className="secondary" disabled={busy || !question.trim()}><MessageCircleQuestion size={18} /> Ask</button>
      </form>
    </Card>
  )
}
