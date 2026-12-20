import { useCallback } from 'react'
import { api, percent, rupees } from '../api'
import { useServerData } from '../hooks'
import { Card, ReadGraph, Row, Table } from '../shared'

const PARTS = [
  ['Risk grade', 'A is low, B is within policy, C is slightly above policy, and D is high'],
  ['Probability of default', 'the share of tested futures in which the loan is not fully repaid by the final date'],
  ['Expected loss', 'the average amount still unpaid across all tested futures'],
  ['Account status', 'RBI groups. Standard is up to date, SMA-0 is up to 30 days past due, SMA-1 up to 60, SMA-2 up to 90, and NPA is over 90'],
  ['Monitor', 'outside the benchmark. It is a point to watch, not a reason to refuse'],
]

/** The credit team's view of one borrower. `version` changes when days pass, so that the risk is worked out again. */
export default function RiskCard({ workerId, version }) {
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const load = useCallback(() => api.risk(workerId), [workerId, version])
  const { data: risk, error } = useServerData(load)
  if (!risk) return <Card title="Risk assessment"><p className="hint">{error || 'Assessing…'}</p></Card>

  const tone = risk.within_policy ? 'good' : 'bad'
  return (
    <Card title="Risk assessment" action={<span className={`tag ${tone}`}>{risk.within_policy ? 'Within policy' : 'Above policy'}</span>}>
      <div className="scores">
        <div><span>Risk grade</span><strong className={tone}>{risk.grade}</strong><span>{risk.label}</span></div>
        <div>
          <span>Probability of default</span><strong>{percent(risk.default_chance, 1)}</strong>
          <span>Policy: up to {percent(risk.policy, 1)}</span>
        </div>
        <div>
          <span>Expected loss</span><strong>{rupees(risk.expected_loss)}</strong>
          <span>On {rupees(risk.exposure)} {risk.is_open_loan ? 'outstanding' : 'for a new loan'}</span>
        </div>
        <div>
          <span>Account status</span><strong>{risk.account_status}</strong>
          <span>{risk.days_past_due} days past due</span>
        </div>
      </div>
      <Row label="Recommendation" value={risk.recommendation} />
      <Table head={['Risk factor', 'Observed', 'Benchmark', 'Assessment']}>
        {risk.factors.map(({ name, value, benchmark, is_strength: isStrength }) => (
          <tr key={name}>
            <th scope="row">{name}</th>
            <td>{value}</td>
            <td>{benchmark}</td>
            <td><span className={`tag ${isStrength ? 'good' : ''}`}>{isStrength ? 'Strength' : 'Monitor'}</span></td>
          </tr>
        ))}
      </Table>
      <ReadGraph title="How to read this assessment" parts={PARTS} />
      <p className="hint">
        Estimated from {risk.futures} possible futures with model {risk.model_version}. Benchmarks are prototype policy. It supports
        the lender’s decision and does not replace it.
      </p>
    </Card>
  )
}
