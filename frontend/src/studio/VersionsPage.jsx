import { Rocket, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { percent, rupees } from '../api'
import { useAction } from '../hooks'
import { Card, ErrorMessage, Field, Table } from '../shared'
import { isOwnComputer, showStart, showTime, studio } from './api'
import { Judged } from './DatasetsPage'

const STATUS = { running: ['Running', ''], failed: ['Failed', 'bad'], stopped: ['Stopped', ''] }
const RESULTS = [
  ['Loans repaid', 'safe_repaid', (value) => percent(value, 1)],
  ['Collected on time', 'collected_on_time', (value) => percent(value, 1)],
  ['Got a loan', 'given_credit', (value) => percent(value)],
  ['Average loan', 'average_loan', rupees],
  ['Low-balance days added', 'extra_short_days', (value) => value.toFixed(1)],
]
const SHORTEST_REASON = 5

export default function VersionsPage() {
  const { versions, current, live, pick, reload } = useOutletContext()
  const { run, busy, error } = useAction()
  const [asking, setAsking] = useState(null) // 'live' or 'delete'
  const [reason, setReason] = useState('')
  const choose = (version) => {
    pick(version)
    setAsking(null)
  }
  const act = (action) => run(async () => {
    await action(current.version, reason.trim())
    setAsking(null)
    setReason('')
    await reload()
  })

  if (!current) return <Card>No versions yet. Run the pipeline to make the first one.</Card>
  const isLive = current.version === live
  return (
    <>
      <Card title="All versions">
        <Table head={['Version', 'Status', 'Made', ...RESULTS.map(([name]) => name)]}>
          {versions.map((item) => {
            const [status, tone] = item.version === live ? ['Live', 'good']
              : STATUS[item.status] ?? (item.can_go_live ? ['Ready', ''] : ['Not ready', 'bad'])
            return (
              <tr key={item.version} className={item.version === current.version ? 'chosen' : ''}>
                <th scope="row"><button className="link" onClick={() => choose(item.version)}>{item.version}</button></th>
                <td><span className={`tag ${tone}`}>{status}</span></td>
                <td>{showStart(item.started)}</td>
                {RESULTS.map(([name, id, show]) => <td key={name}>{item.results ? show(item.results[id]) : '–'}</td>)}
              </tr>
            )
          })}
        </Table>
        <p className="hint">Do not pick a version only because it did best here. If you test many on the same people, one will look good by luck.</p>
      </Card>

      <Card title={`${current.version}${isLive ? ', used by the portal now' : ''}`} action={<span className="hint">Took {showTime(current.seconds)}</span>}>
        {current.note && <p className="hint">{current.note}</p>}
        {current.approval && <p>Signed off by {current.approval.by}, {showStart(current.approval.at)}: “{current.approval.reason}”</p>}
        {current.checks ? (
          <ul className="judged">{current.checks.map((check) => <Judged key={check.name} {...check} />)}</ul>
        ) : <p>{current.status === 'running' ? 'The checks come at the end of the run.' : current.problem || 'This run did not reach the checks.'}</p>}
        {current.pass_marks && (
          <details>
            <summary>How the pass mark was chosen</summary>
            <p>The lowest mark with at least 95% of loans repaid wins. These people are not the test people.</p>
            <Table head={['Futures that must repay', 'Loans really repaid', 'Got a loan', 'Average loan', 'Result']}>
              {current.pass_marks.map((row) => (
                <tr key={row.pass_mark}>
                  <th scope="row">{percent(row.pass_mark, 1)}</th>
                  <td>{percent(row.repaid, 1)}</td>
                  <td>{percent(row.given_credit)}</td>
                  <td>{rupees(row.average_loan)}</td>
                  <td>{row.pass_mark === current.pass_mark ? <span className="tag good">Chosen</span> : '–'}</td>
                </tr>
              ))}
            </Table>
          </details>
        )}
        <ErrorMessage>{error}</ErrorMessage>
        {isOwnComputer && !isLive && current.status !== 'running' && (asking ? (
          <div className="refusal">
            <strong>{asking === 'live' ? `Put ${current.version} live?` : `Delete ${current.version}?`}</strong>
            <p>{asking === 'live'
              ? `New limits and loans will use ${current.version} at once. Loans that are running keep their own AI. You can go back to ${live ?? 'another version'} at any time.`
              : 'Its models and results will be gone for good.'}</p>
            {asking === 'live' && (
              <Field label="Why is it ready? Your name and reason are saved" maxLength={200} value={reason}
                onChange={(event) => setReason(event.target.value)} />
            )}
            <div className="buttons">
              <button className="primary small" disabled={busy || (asking === 'live' && reason.trim().length < SHORTEST_REASON)} onClick={() => act(asking === 'live' ? studio.putLive : studio.remove)}>
                {asking === 'live' ? 'Sign off and put live' : 'Yes, delete it'}
              </button>
              <button className="secondary small" onClick={() => setAsking(null)}>Cancel</button>
            </div>
          </div>
        ) : (
          <div className="buttons">
            <button className="primary small" disabled={!current.can_go_live} onClick={() => setAsking('live')}><Rocket size={16} /> Put live</button>
            <button className="link" onClick={() => setAsking('delete')}><Trash2 size={16} /> Delete</button>
            {!current.can_go_live && <span className="hint">Only a version that passes every check can go live.</span>}
          </div>
        ))}
      </Card>
    </>
  )
}
