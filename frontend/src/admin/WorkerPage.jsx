import { ArrowLeft } from 'lucide-react'
import { useCallback } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, percent, rupees, showDate } from '../api'
import { useAction, useServerData } from '../hooks'
import { Card, ErrorMessage, Row, Table } from '../shared'
import ApplicationTable from './ApplicationTable'
import IncomeChart from '../IncomeChart'
import NetworkDrawing from './NetworkDrawing'
import RiskCard from './RiskCard'
import Simulation from './Simulation'

const REFRESH = 3000
const RECENT = 10
const WEEKS = [
  ['normal', 7, 'Usual week'], ['good_week', 7, 'Higher-income week'], ['bad_week', 7, 'Lower-income week'],
  ['income_stops', 7, 'Income pause'], ['empty_account', 7, 'Low balance on debit day'], ['normal', 28, 'Skip 4 weeks'],
]
const STATUSES = {
  announced: 'Announced', paid: 'Paid', paid_by_worker: 'Paid by borrower', nothing_due: 'Nothing due', skipped: 'Skipped',
  waiting: 'Awaiting payment', missed: 'Not received', failed: 'Returned',
}
const REASONS = {
  steady: 'Usual week', good_week: 'Higher income', bad_week: 'Lower income', careful_month: 'Lower forecast',
  living_money_first: 'Expenses protected', no_income: 'Income pause', low_balance: 'Insufficient balance',
  bank_failed: 'Bank unavailable', autopay_off: 'AutoPay off', skipped: 'Free skip used', missed: 'Not received',
  paid_by_you: 'Paid by borrower', loan_closed: 'Loan closed',
}

export default function WorkerPage() {
  const { workerId } = useParams()
  const load = useCallback(() => api.worker(workerId), [workerId])
  const { data: worker, setData: setWorker, error: loadError } = useServerData(load, REFRESH)
  const { run, busy, error } = useAction()
  if (!worker) return <p className="loading">{loadError || 'Loading…'}</p>

  const { profile, loan, debits, history } = worker
  const change = (action) => run(async () => setWorker(await action()))

  return (
    <>
      <div className="page-title">
        <div>
          <Link className="link" to="/admin/workers"><ArrowLeft size={16} /> All workers</Link>
          <h1>{worker.name}</h1>
          <p className="hint">{[worker.work_type, worker.city, ...worker.sources].filter(Boolean).join(' · ')}</p>
        </div>
      </div>
      <ErrorMessage>{error}</ErrorMessage>

      <Card className="controls">
        <div className="control">
          <span>Scenario testing: move the account forward</span>
          <div className="buttons">
            {WEEKS.map(([scenario, days, label]) => (
              <button
                key={label} className="secondary small" disabled={busy || !loan?.remaining}
                onClick={() => change(() => api.passDays(workerId, scenario, days))}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        {loan?.remaining > 0 && (
          <div className="control">
            <span>Account care</span>
            <strong className={loan.care_step === 'on_track' ? 'good' : 'bad'}>{loan.care}</strong>
          </div>
        )}
      </Card>

      {profile && <RiskCard workerId={workerId} version={`${loan?.days}-${loan?.remaining}-${loan?.care_step}`} />}

      <div className="two-columns">
        <Card title="Work portfolio">
          {profile ? (
            <>
              <IncomeChart profile={profile} monthlyLiving={profile.monthly_living_cost} />
              <PaymentsRead history={history} profile={profile} />
            </>
          ) : (
            <p className="hint">Not shared yet. The person must sign in and agree first.</p>
          )}
        </Card>
        <Card title="Latest decision"><LatestDecision worker={worker} /></Card>
      </div>

      {profile && <Simulation key={`${worker.id}-${worker.loan?.amount}`} worker={worker} />}

      {debits.length > 0 && (
        <Card title="Weekly AutoPay decisions">
          <Table head={['Week', 'Debit date', 'Income', 'Amount', 'Result', 'Low estimate', 'Outstanding', 'Reason']}>
            {debits.slice(-RECENT).reverse().map((debit) => (
              <tr key={debit.id}>
                <th scope="row">{debit.week}</th>
                <td>{showDate(debit.date)}</td>
                <td>{rupees(debit.income)}</td>
                <td>{rupees(debit.amount)}</td>
                <td>{STATUSES[debit.status]}</td>
                <td>{debit.monthly_low ? rupees(debit.monthly_low) : '–'}</td>
                <td>{rupees(debit.remaining)}</td>
                <td>{REASONS[debit.reason]}</td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      <Card title="Loan requests"><ApplicationTable applications={worker.applications} /></Card>
    </>
  )
}

function LatestDecision({ worker }) {
  const { profile, debits } = worker
  // A week with a real amount explains more than a week of ₹0.
  const latest = debits.findLast((debit) => debit.thinking) ?? debits.findLast((debit) => debit.monthly_low)
  if (latest) {
    const share = latest.income ? latest.amount / latest.income : 0
    return (
      <>
        {latest.thinking && worker.network && (
          <NetworkDrawing network={worker.network} thinking={{ ...latest.thinking, share }} />
        )}
        <Row label="Week" value={latest.week} />
        <Row label="New income since last debit" value={rupees(latest.income)} />
        <Row label="Amount chosen" value={`${rupees(latest.amount)} (${percent(share, 1)})`} />
        <Row label="Low estimate, next 30 days" value={rupees(latest.monthly_low)} />
        <Row label="Essential expenses, 30 days" value={rupees(profile.monthly_living_cost)} />
        <Row label="Bank balance" value={rupees(worker.balance)} />
        {latest.thinking && <Row label="Time to decide" value={`${latest.thinking.milliseconds.toFixed(2)} ms`} />}
      </>
    )
  }
  if (!profile) return <p className="hint">Decisions will show here.</p>
  return (
    <>
      <Row label="Eligible limit" value={profile.safe_limit ? rupees(profile.safe_limit) : 'Not eligible yet'} />
      <Row label="Possible futures tested" value="400" />
      <Row label="At this limit, repaid in" value={profile.safe_limit ? percent(profile.repay_chance, 1) : '–'} />
      <Row label="Essential expenses, 30 days" value={rupees(profile.monthly_living_cost)} />
      <Row label="Other loans, 30 days" value={rupees(profile.lender_sees.other_loans_a_month)} />
    </>
  )
}

/** How many payments were read, and the money that was not counted as work income. */
function PaymentsRead({ history, profile }) {
  const groups = Object.entries(Object.groupBy(profile.ignored, (item) => item.reason))
  return (
    <div className="ignored">
      <Row label="Payments read" value={`${history.payments.toLocaleString('en-IN')}, ${history.origins.join(' and ')}`} />
      <Row label="Confirmed by a bank" value={history.bank_confirmed ? 'Yes' : 'No, uploaded file'} />
      {groups.map(([reason, items]) => (
        <Row key={reason} label={`Not counted: ${reason} (${items.length})`}
          value={rupees(items.reduce((total, item) => total + item.amount, 0))} />
      ))}
    </div>
  )
}
