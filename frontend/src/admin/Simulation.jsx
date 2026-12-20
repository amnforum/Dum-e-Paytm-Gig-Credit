import { Play } from 'lucide-react'
import { useState } from 'react'
import { api, percent, rupees } from '../api'
import { useAction } from '../hooks'
import { Card, ErrorMessage, Field, Row } from '../shared'
import NetworkDrawing from './NetworkDrawing'
import SimulationChart from './SimulationChart'

const SMALLEST = 3000
const LARGEST = 75000
const STEP = 500
const PLANNED_WEEKS = 26

/** Creates one borrower's AI for an amount and plays the loan in every possible future. */
export default function Simulation({ worker }) {
  const { run, busy, error } = useAction()
  const [amount, setAmount] = useState(worker.loan?.amount ?? (worker.profile.safe_limit || SMALLEST))
  const [result, setResult] = useState(null)

  const start = (event) => {
    event.preventDefault()
    run(async () => setResult(await api.simulate(worker.id, Number(amount))))
  }

  return (
    <Card title="Loan simulation">
      <form className="simulation-form" onSubmit={start}>
        <Field label="Loan amount (₹)" type="number" min={SMALLEST} max={LARGEST} step={STEP} required
          value={amount} onChange={(event) => setAmount(event.target.value)} />
        <button className="primary" disabled={busy}><Play size={16} /> {busy ? 'Running…' : 'Run simulation'}</button>
      </form>
      <p className="hint">Tests this amount as a new loan starting today, with today's income and balance. Nothing is saved.</p>
      <ErrorMessage>{error}</ErrorMessage>
      {result && (
        <>
          <div className="scores">
            <div><span>Result</span><strong className={result.is_safe ? 'good' : 'bad'}>{result.is_safe ? 'Within policy' : 'Above policy'}</strong></div>
            <div><span>Futures repaid (need {percent(result.pass_mark, 1)})</span><strong>{percent(result.repay_chance, 1)}</strong></div>
            <div><span>Low-balance days added a month (max 1)</span><strong>{result.tight_days.toFixed(1)}</strong></div>
            <div><span>Usually repaid in</span><strong>{result.weeks ? `${result.weeks} weeks` : 'Not repaid'}</strong></div>
          </div>
          <div className="halves">
            <div>
              <h3>Outstanding over time</h3>
              <SimulationChart paths={result.owed_paths} middle={result.owed_middle} plannedWeeks={PLANNED_WEEKS} />
              <p className="hint">Showing {result.owed_paths.length} of {result.futures} tested futures.</p>
            </div>
            <div>
              <h3>This borrower's own AI</h3>
              <NetworkDrawing network={result.network} />
            </div>
          </div>
          <div className="halves parameters">
            <div>
              <Row label="Size of this AI" value={`${result.parameters} parameters`} />
              <Row label="Time to create it" value={`${result.created_ms.toFixed(1)} ms`} />
              <Row label="Time to test it" value={`${Math.round(result.tested_ms)} ms`} />
              <Row label="Who runs the loan" value={result.used_own_ai ? 'Own AI' : 'Simple rule, it tested better'} />
            </div>
            <div>
              <Row label="Expected income, next 30 days" value={rupees(result.next_month_middle)} />
              <Row label="Low estimate, next 30 days" value={rupees(result.next_month_low)} />
              <Row label="AutoPay maximum at a time" value={rupees(result.most_per_debit)} />
              {result.examples.map(({ name, income, to_loan: taken }) => (
                <Row key={name} label={`${name}, earns ${rupees(income)}`} value={`Takes ${rupees(taken)}`} />
              ))}
            </div>
          </div>
        </>
      )}
    </Card>
  )
}
