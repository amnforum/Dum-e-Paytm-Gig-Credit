import { api, percent, rupees } from '../api'
import { useServerData } from '../hooks'
import { Card, Table } from '../shared'

const METHODS = [['fixed_emi', 'Fixed EMI'], ['fixed_share', 'Fixed share'], ['simple_rule', 'Simple rule'], ['neural_loan', 'Neural Loan']]
const MEASURES = [
  ['collected_on_time', 'Money collected on time', (value) => percent(value)],
  ['months_behind', 'Months behind schedule', (value) => percent(value)],
  ['failed_debits', 'Debits that failed', (value) => percent(value, 1)],
  ['extra_short_days', 'Extra days short of living money', (value) => value.toFixed(1)],
]

export default function ProofPage() {
  const { data: proof, error } = useServerData(api.proof)
  if (!proof) return <p className="loading">{error || 'Loading…'}</p>
  const { forecast, limits, repayment, new_users: newUsers, published } = proof
  const safe = limits.safe_limit
  return (
    <>
      <div className="page-title"><h1>Proof test</h1><p className="hint">Model version {proof.version}, now live</p></div>
      <Card title={`${proof.workers.toLocaleString('en-IN')} generated gig workers the model never saw`} className="proof">
        <Table head={['Same person, same loan', ...METHODS.map(([, name]) => name)]}>
          {MEASURES.map(([id, label, format]) => (
            <tr key={id}>
              <th scope="row">{label}</th>
              {METHODS.map(([method]) => <td key={method}>{format(repayment[method][id])}</td>)}
            </tr>
          ))}
        </Table>
        <ul className="findings">
          <li>
            <strong>{safe.repaid >= 0.95 ? 'The safe limit kept its 95% promise.' : 'The safe limit fell short of its 95% promise.'}</strong> It predicted {percent(limits.promised_repaid, 1)} of loans
            repaid. {percent(safe.repaid, 1)} were. It refused {percent(1 - safe.given_credit)} of people.
          </li>
          <li>
            <strong>It chose better than income alone.</strong> When the same total money is lent to everyone by income,
            only {percent(limits.income_rule.repaid, 1)} repaid.
          </li>
          <li>
            <strong>Bad bank days do not break it.</strong> If one debit in ten fails at the bank, it still
            collects {percent(repayment.neural_loan_bad_bank.collected_on_time)} on time.
          </li>
          <li>
            <strong>Every AI is tested before it is used.</strong> {percent(limits.used_own_ai)} of loans passed with the
            worker’s own AI. The simple rule ran the rest.
          </li>
          <li>
            <strong>The forecast beat a 3-month average.</strong> Monthly error
            was {rupees(forecast.error_rupees)}, against {rupees(forecast.simple_average_error_rupees)}.
          </li>
        </ul>
      </Card>

      <Card title="New users, with less history">
        <Table head={['History they bring', 'Got a first loan', 'Average loan', 'Repaid']}>
          {Object.entries(newUsers).map(([days, result]) => (
            <tr key={days}>
              <th scope="row">{days} days</th>
              <td>{percent(result.given_credit)}</td>
              <td>{rupees(result.average_loan)}</td>
              <td>{percent(result.repaid, 1)}</td>
            </tr>
          ))}
        </Table>
      </Card>

      <Card title="Our generated workers against published Indian figures">
        <p>No public dataset holds real people's daily gig income. So the training histories are generated and matched to these figures.</p>
        <Table head={['Figure', 'Published', 'Ours', 'Source']}>
          {published.map(({ name, published: real, ours, unit, source, link }) => (
            <tr key={name}>
              <th scope="row">{name}</th>
              <td>{unit === 'rupees' ? rupees(real) : percent(real)}</td>
              <td>{unit === 'rupees' ? rupees(ours) : percent(ours)}</td>
              <td className="text"><a href={link} target="_blank" rel="noreferrer">{source}</a></td>
            </tr>
          ))}
        </Table>
      </Card>

      <Card title="Results for each kind of work">
        <Table head={['Work', 'Fixed EMI, on time', 'Neural Loan, on time', 'Got a safe loan', 'Average safe loan', 'Safe loans repaid']}>
          {Object.entries(proof.by_work_type).map(([name, result]) => (
            <tr key={name}>
              <th scope="row">{name}</th>
              <td>{percent(result.fixed_emi.collected_on_time)}</td>
              <td>{percent(result.neural_loan.collected_on_time)}</td>
              <td>{percent(safe.by_work_type[name].given_credit)}</td>
              <td>{rupees(safe.by_work_type[name].average_loan)}</td>
              <td>{percent(safe.by_work_type[name].repaid)}</td>
            </tr>
          ))}
        </Table>
      </Card>
    </>
  )
}
