import { ArrowRight, Check, Repeat } from 'lucide-react'
import { Link, useNavigate, useOutletContext } from 'react-router-dom'
import { api, percent, rupees } from '../api'
import { useAction, useServerData } from '../hooks'
import { Card, Choices, ErrorMessage, Table } from '../shared'
import { isOwnComputer, showStart } from './api'

const VERDICTS = [
  { value: 'too_low', label: 'Too low' }, { value: 'right', label: 'Right' }, { value: 'too_high', label: 'Too high' },
]
const STATUS = {
  paid: 'Paid', paid_by_worker: 'Paid by borrower', nothing_due: 'Nothing due', skipped: 'Skipped', missed: 'Not received',
  failed: 'Not completed',
}

/** Is the live model still good, do people agree with it, and what should the next version learn? */
export default function EvaluationPage() {
  const { versions, live } = useOutletContext()
  const { data: feedback, setData: setFeedback, error: loadError } = useServerData(api.feedback)
  const { run, busy, error } = useAction()
  const version = versions.find((item) => item.version === live)
  if (!feedback || !version) return <ErrorMessage>{loadError || (!version && 'Put a version live first.')}</ErrorMessage>

  const review = (id, verdict) => run(async () => setFeedback(await api.review(id, verdict)))
  return (
    <>
      <Cycle version={version} feedback={feedback} />
      <Scorecard version={version} feedback={feedback} />
      <ErrorMessage>{error}</ErrorMessage>
      <Reviews decisions={feedback.decisions} {...{ review, busy }} />
      <NextRun plan={feedback.next_run} live={live} />
    </>
  )
}

function Cycle({ version, feedback }) {
  const { total, needed, is_ready: isReady } = feedback.next_run
  const steps = [
    ['Train', version.version, true],
    ['Test', `${version.checks.filter(({ passed }) => passed).length} of ${version.checks.length} checks passed`, true],
    ['Human sign-off', version.approval ? version.approval.by : 'Before sign-off was added', Boolean(version.approval)],
    ['Live', 'Checked in the portal', true],
    ['Human review', `${total} of ${needed} reviews`, total >= needed],
    ['Feedback', isReady ? 'Ready for the next run' : total >= needed ? 'No change needed' : 'Waiting for reviews', total >= needed],
  ]
  return (
    <Card title="The full cycle" action={<span className="hint"><Repeat size={14} /> Feedback starts the next run</span>}>
      <ol className="cycle">
        {steps.map(([name, note, isDone], index) => (
          <li key={name} className={isDone ? 'done' : ''}>
            <span className="step-icon">{isDone ? <Check size={16} /> : index + 1}</span>
            <strong>{name}</strong>
            <span>{note}</span>
          </li>
        ))}
      </ol>
      {version.approval && <p className="hint">Signed off {showStart(version.approval.at)}: “{version.approval.reason}”</p>}
    </Card>
  )
}

function Scorecard({ version, feedback }) {
  const { tested, live, goals } = feedback
  const rows = [
    ['Income stays above the low estimate', percent(tested.low_held, 1), live.low_held, percent, goals.low_held],
    ['Weekly payments completed', percent(tested.completed, 1), live.completed, percent, goals.completed],
    ['People agree with the AI', '–', live.agreed, percent, goals.agreed],
    ['Typical forecast error, a month', rupees(tested.forecast_error), live.forecast_error, rupees, null],
  ]
  return (
    <Card title={`Evaluation of ${version.version}`}>
      <Table head={['Question', 'Before going live', 'Live now', 'Checked on', 'Goal', 'Result']}>
        {rows.map(([name, before, { value, count }, show, goal]) => (
          <tr key={name}>
            <th scope="row">{name}</th>
            <td>{before}</td>
            <td>{value === null ? '–' : show(value)}</td>
            <td>{count}</td>
            <td>{goal ? percent(goal) : '–'}</td>
            <td>{!goal || value === null ? '–' : <span className={`tag ${value >= goal ? 'good' : 'bad'}`}>{value >= goal ? 'Good' : 'Watch'}</span>}</td>
          </tr>
        ))}
      </Table>
      <p className="hint">“Before” uses 1,000 test people. “Live now” uses the accounts in this portal, so a few cases can move it a lot.</p>
    </Card>
  )
}

function Reviews({ decisions, review, busy }) {
  return (
    <Card title="Human review">
      <p>Was the weekly amount right for this person? Decisions that need attention come first. Your answer never changes a payment.</p>
      {decisions.length === 0 ? <p className="hint">No decisions yet.</p> : (
        <Table head={['Borrower', 'Week', 'Income', 'AI took', 'What happened', 'The amount was']}>
          {decisions.map((item) => (
            <tr key={item.id}>
              <th scope="row"><Link to={`/admin/workers/${item.worker_id}`}>{item.worker_name}</Link></th>
              <td>{item.week}</td>
              <td>{rupees(item.income)}</td>
              <td>{rupees(item.amount)}{item.income > 0 && ` (${percent(item.amount / item.income)})`}</td>
              <td>{item.why ? <span className="tag bad">{item.why}</span> : STATUS[item.status]}</td>
              <td>
                <Choices label={`Week ${item.week}, the amount was`} options={VERDICTS} value={item.verdict} disabled={busy}
                  onChange={(verdict) => review(item.id, verdict)} />
              </td>
            </tr>
          ))}
        </Table>
      )}
    </Card>
  )
}

function NextRun({ plan, live }) {
  const navigate = useNavigate()
  const { counts, total, needed, now, new: next, is_ready: isReady } = plan
  return (
    <Card title="What the next version will learn">
      <div className="scores">
        <div><span>Too low</span><strong>{counts.too_low}</strong></div>
        <div><span>Right</span><strong>{counts.right}</strong></div>
        <div><span>Too high</span><strong>{counts.too_high}</strong></div>
        <div><span>{plan.setting}</span><strong>{now === next ? now : `${now} → ${next}`}</strong></div>
      </div>
      <p>
        {total < needed ? `${needed - total} more reviews are needed before the feedback counts.`
          : now === next ? 'The reviews do not ask for a change.'
            : next > now ? 'Reviewers said the AI takes too much, so the next version will learn to leave more with the borrower.'
              : 'Reviewers said the AI takes too little, so the next version will learn to collect a little more.'}
      </p>
      {isOwnComputer && <button className="primary small" disabled={!isReady} onClick={() => navigate('../pipeline', { state: {
        settings: plan.settings, note: `Feedback on ${live}: ${counts.too_high} too high, ${counts.too_low} too low, ${counts.right} right` } })}>
        Use this feedback in a new run <ArrowRight size={16} />
      </button>}
    </Card>
  )
}
