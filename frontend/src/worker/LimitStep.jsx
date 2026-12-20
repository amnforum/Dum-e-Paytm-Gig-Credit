import { useEffect, useState } from 'react'
import { api, percent, rupees } from '../api'
import Banker from '../banker/Banker'
import { KEEP_BUILDING, limitTour, NO_SAFE_LOAN, offerOf, refusalOf } from '../banker/lines'
import { Card, ErrorMessage, Row, Table } from '../shared'
import HistoryCard from './HistoryCard'
import MonthlyGuide from './MonthlyGuide'
import WorkProfile from './WorkProfile'
import WorkScore from './WorkScore'

const STEP = 500
const ROOM_ABOVE_LIMIT = 1.5 // Lets the worker see why a larger loan is above the limit.
const WAIT_FOR_SLIDER = 150 // Milliseconds

export default function LimitStep({ credit, setCredit, run, busy, banker }) {
  const { profile, terms, guide, history } = credit
  const [amount, setAmount] = useState(profile.safe_limit)
  const { plan, error } = usePlan(amount)
  const [refusal, setRefusal] = useState(null)

  if (!profile.safe_limit) {
    const daysLeft = profile.days_needed - profile.days_seen
    const isNew = daysLeft > 0
    return (
      <>
        <Banker {...banker(isNew ? KEEP_BUILDING : NO_SAFE_LOAN)} />
        <Card title={isNew ? `${daysLeft} more days of history needed` : 'Your limit is not ready yet'}>
          <p>
            {isNew
              ? 'Keep getting paid in this account, or add a statement from another bank or UPI app to finish sooner.'
              : 'Your portfolio is saved. Your work score shows what can raise your limit. You can check again after your next payments.'}
          </p>
          {isNew && <progress className="light" value={profile.days_seen} max={profile.days_needed} aria-label="History collected" />}
        </Card>
        <div className="two-columns">
          <WorkProfile profile={profile} />
          <div className="stack">
            <HistoryCard {...{ history, setCredit, run, busy }} />
            <WorkScore score={profile.score} />
          </div>
        </div>
      </>
    )
  }

  const largest = Math.min(Math.ceil((profile.safe_limit * ROOM_ABOVE_LIMIT) / STEP) * STEP, terms.maximum)
  const isSafe = amount <= profile.safe_limit
  const choose = (value) => { setAmount(value); setRefusal(null) }
  const apply = () =>
    run(async () => {
      const { application, worker } = await api.applyForLoan(amount)
      if (application.decision === 'approved') setCredit(worker)
      else setRefusal(application)
    })

  return (
    <>
      <Banker {...banker(refusal ? refusalOf(refusal.decision) : offerOf(profile.safe_limit))} tour={limitTour(credit, plan)} />
      <ErrorMessage>{error}</ErrorMessage>
      <Card className="scores key-numbers">
        {[['You earn a month, about', rupees(profile.monthly_income)], ['Essential expenses a month', rupees(profile.monthly_living_cost)],
          ['Work score, out of 100', profile.score.total], ['Your limit', rupees(profile.safe_limit)]].map(([label, value]) => (
          <div key={label}><span>{label}</span><strong>{value}</strong></div>
        ))}
      </Card>
      <div className="two-columns">
        <div className="stack">
          <WorkProfile profile={profile} />
          <WorkScore score={profile.score} />
          <HistoryCard {...{ history, setCredit, run, busy }} />
        </div>
        <div className="stack">
        <Card id="your-plan">
          <div className="limit">
            <span>You are eligible for up to</span>
            <strong>{rupees(profile.safe_limit)}</strong>
          </div>
          <label htmlFor="amount">Try an amount</label>
          <output className="big-amount">{rupees(amount)}</output>
          <input
            id="amount" type="range" min={terms.minimum} max={largest} step={STEP} value={amount}
            onChange={(event) => choose(Number(event.target.value))}
          />
          {plan && (
            <>
              <Row label="Repayment confidence" value={percent(plan.repay_chance)} />
              <Row label="Low-balance days added a month" value={plan.tight_days.toFixed(1)} />
              <Row label="Usually repaid in" value={plan.weeks ? `${plan.weeks} weeks` : 'More than 32 weeks'} />
              <Table head={['Kind of week', 'You earn', 'To loan', 'You keep']}>
                {plan.examples.map(({ name, income, to_loan: taken }) => (
                  <tr key={name}>
                    <th scope="row">{name.replace(' week', '')}</th>
                    <td>{rupees(income)}</td>
                    <td>{rupees(taken)}</td>
                    <td className="good">{rupees(income - taken)}</td>
                  </tr>
                ))}
              </Table>
              <Row label="AutoPay never takes more than" value={`${rupees(plan.most_per_debit)} at a time`} />
            </>
          )}
          <Row label="You repay in total" value={rupees(amount * (1 + terms.cost_rate))} />
          {refusal && <p className="refusal" role="alert">{refusalOf(refusal.decision).message.en}</p>}
          <LenderSees facts={profile.lender_sees} />
          {isSafe ? (
            <button className="primary" onClick={apply} disabled={busy}>
              {busy ? 'Asking the lender…' : 'Agree to AutoPay and apply'}
            </button>
          ) : (
            <div className="refusal" role="status">
              <p>This amount is above your current limit. A good repayment record can raise it.</p>
              <button className="secondary" onClick={() => choose(profile.safe_limit)}>
                Use {rupees(profile.safe_limit)}
              </button>
            </div>
          )}
        </Card>
        <MonthlyGuide guide={{ ...guide, to_loan: plan?.first_month ?? 0, left: guide.left - (plan?.first_month ?? 0) }} />
        </div>
      </div>
    </>
  )
}

/** Shown before applying, so the worker knows exactly what is shared. */
function LenderSees({ facts }) {
  const days = facts.days_of_history
  return (
    <details>
      <summary>What the lender will see</summary>
      <Row label="Work" value={`${facts.work_type}, ${facts.paid_by.join(', ')}`} />
      <Row label="History" value={`${days} days${facts.bank_confirmed ? ', confirmed by bank' : ''}`} />
      <Row label="Average month" value={rupees(facts.average_month)} />
      <Row label="Careful estimate, a month" value={rupees(facts.careful_month)} />
      <Row label="Work score" value={facts.work_score} />
      <Row label="Other loans, a month" value={rupees(facts.other_loans_a_month)} />
      <Row label="Weeks paid on time" value={facts.weeks_paid_on_time === '0 of 0' ? 'First loan' : facts.weeks_paid_on_time} />
    </details>
  )
}

/** Tests each amount the worker tries. */
function usePlan(amount) {
  const [plan, setPlan] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!amount) return undefined
    let current = true
    const timer = setTimeout(() => {
      api.tryAmount(amount).then(
        (result) => { if (current) { setPlan(result); setError('') } },
        (problem) => current && setError(problem.message),
      )
    }, WAIT_FOR_SLIDER)
    return () => { current = false; clearTimeout(timer) }
  }, [amount])

  return { plan, error }
}
