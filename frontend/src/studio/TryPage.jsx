import { Play, Upload } from 'lucide-react'
import { useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { percent, rupees } from '../api'
import { useAction } from '../hooks'
import { Card, ErrorMessage, Field, Table } from '../shared'
import { studio } from './api'
import { VersionPicker } from './StudioPage'

const WORK_TYPES = ['Delivery and rides', 'Home services', 'Freelancer', 'Creator']
const showChange = (value) => `${value > 0 ? '+' : ''}${percent(value)}`
const SLIDERS = [
  ['income_change', 'Change income', -0.8, 1, 0.05, showChange],
  ['living_cost_change', 'Change essential expenses', -0.5, 1, 0.05, showChange],
  ['history_days', 'History we have', 45, 180, 15, (value) => `${value} days`],
  ['amount', 'Loan to test', 3000, 75000, 500, rupees],
]
const showExample = (position) => ({ examples }) => `${rupees(examples[position].to_loan)} of ${rupees(examples[position].income)}`
const RESULTS = [
  ['Eligible limit', (result) => (result.safe_limit ? rupees(result.safe_limit) : 'Not eligible yet')],
  ['The loan you tested', (result) => (result.is_safe ? 'Within policy' : 'Above policy')],
  ['Futures repaid', (result) => `${percent(result.repay_chance, 1)}, needs ${percent(result.pass_mark, 1)}`],
  ['Low-balance days added a month', (result) => `${result.tight_days.toFixed(1)}, at most 1`],
  ['Usually repaid in', (result) => (result.weeks ? `${result.weeks} weeks` : 'Not repaid')],
  ['Next month, expected', (result) => rupees(result.next_month.middle)],
  ['Next month, low estimate', (result) => rupees(result.next_month.low)],
  ['Lower-income week takes', showExample(0)], ['Usual week takes', showExample(1)], ['Higher-income week takes', showExample(2)],
]

export default function TryPage() {
  const { versions, live, current } = useOutletContext()
  const trained = versions.filter(({ status }) => status === 'done')
  const [choice, setChoice] = useState(null)
  if (!trained.length) return <Card>Run the pipeline first. You can try a version when it is done.</Card>
  const version = [choice, current.version, live, trained[0].version].find((name) => trained.some((item) => item.version === name))
  return (
    <>
      <Card><VersionPicker versions={trained} live={live} value={version} onChange={setChoice} label="Version to try" /></Card>
      <TryPerson version={version} live={live} />
      <CheckFile key={version} version={version} />
    </>
  )
}

/** One person from the final test, with what-if changes. The live version answers the same question beside it. */
function TryPerson({ version, live }) {
  const { run, busy, error } = useAction()
  const [trial, setTrial] = useState({ work_type: 1, number: 4, amount: 10000, income_change: 0, living_cost_change: 0, history_days: 180 })
  const [results, setResults] = useState(null)
  const change = (name) => (event) => setTrial({ ...trial, [name]: Number(event.target.value) })
  const start = (event) => {
    event.preventDefault()
    const asked = [...new Set([version, live].filter(Boolean))]
    run(async () => setResults(await Promise.all(asked.map((name) => studio.tryPerson(name, trial)))))
  }
  return (
    <Card title="Try it on one person">
      <form onSubmit={start}>
        <div className="settings">
          <label className="field">
            <span>Kind of work</span>
            <select value={trial.work_type} onChange={change('work_type')}>
              {WORK_TYPES.map((name, i) => <option key={name} value={i}>{name}</option>)}
            </select>
          </label>
          <Field label="Test person, 1 to 250" type="number" min="1" max="250" required value={trial.number || ''} onChange={change('number')} />
          {SLIDERS.map(([name, label, min, max, step, show]) => (
            <label key={name}>
              <span className="row"><span>{label}</span><strong>{show(trial[name])}</strong></span>
              <input type="range" {...{ min, max, step }} value={trial[name]} onChange={change(name)} />
            </label>
          ))}
        </div>
        <button className="primary" disabled={busy}><Play size={16} /> {busy ? 'Testing…' : 'Test'}</button>
      </form>
      <ErrorMessage>{error}</ErrorMessage>
      {results && (
        <>
          <p className="message">This person earns {rupees(results[0].month)} a month and needs {rupees(results[0].living_cost)} to live.</p>
          <Table head={['Result', ...results.map((result) => `${result.version}${result.version === live ? ' (live)' : ''}`)]}>
            {RESULTS.map(([label, show]) => (
              <tr key={label}>
                <th scope="row">{label}</th>
                {results.map((result) => <td key={result.version}>{show(result)}</td>)}
              </tr>
            ))}
          </Table>
        </>
      )}
    </Card>
  )
}

/** The first step towards real data: does the forecast hold for people it was not made from? */
function CheckFile({ version }) {
  const { run, busy, error } = useAction()
  const [result, setResult] = useState(null)
  const send = (event) => {
    const [file] = event.target.files
    event.target.value = ''
    if (file) {
      run(async () => {
        setResult(null)
        setResult(await studio.checkFile(version, file))
      })
    }
  }
  return (
    <Card title="Test the income model on your own data">
      <p>
        A CSV with the columns <code>person</code>, <code>date</code> and <code>amount</code>, one row for each payment from
        work. Each person needs at least 210 days. Use codes instead of real names. The file is not saved.
      </p>
      <div className="buttons">
        <label className={`secondary small file ${busy ? 'busy' : ''}`}>
          <Upload size={16} /> {busy ? 'Testing…' : 'Choose a file'}
          <input type="file" accept=".csv" disabled={busy} onChange={send} />
        </label>
      </div>
      <ErrorMessage>{error}</ErrorMessage>
      {result && (
        <Table head={['Result on your data', `Version ${version}`]}>
          <tr><th scope="row">Tested</th><td>{result.people} people, {result.months_tested.toLocaleString('en-IN')} forecasts</td></tr>
          <tr><th scope="row">Income stayed above the low estimate (goal: 90%)</th><td>{percent(result.low_estimate_held, 1)}</td></tr>
          <tr><th scope="row">Forecast error a month</th><td>{rupees(result.error_rupees)}</td></tr>
          <tr><th scope="row">Error of a 3-month average</th><td>{rupees(result.simple_average_error_rupees)}</td></tr>
        </Table>
      )}
    </Card>
  )
}
