import { Check, Circle, LoaderCircle, Play, RotateCcw, Square, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useLocation, useOutletContext } from 'react-router-dom'
import { useAction } from '../hooks'
import { Card, ErrorMessage, Field, ReadGraph } from '../shared'
import { isOwnComputer, showStart, showTime, studio } from './api'
import { LineChart } from './charts'
import { VersionPicker } from './StudioPage'

const LEARNING_PARTS = [
  ['Left to right', 'training steps. In each step the model practises on different people'],
  ['Up and down', 'the cost of its mistakes. Lower is better'],
  ['First drop', 'it learned the main idea quickly'],
  ['Small ups and downs', 'normal, because some groups of people are harder than others'],
  ['Never reaches 0', 'some incomes fall too much for any plan to work'],
]
const ICONS = { done: Check, running: LoaderCircle, waiting: Circle, failed: X, stopped: Square }

export default function PipelinePage() {
  const { versions, current, live, pick, reload, wait, timeLimit } = useOutletContext()
  const { run, busy, error } = useAction()
  const isRunning = versions.some(({ status }) => status === 'running')

  const start = (settings, note) => run(async () => {
    const { version } = await studio.start(settings, note)
    pick(version)
    await reload()
    window.scrollTo({ top: 0, behavior: 'smooth' })
  })
  const stop = () => run(async () => {
    await studio.stop(current.version)
    await reload()
  })

  return (
    <>
      {current && (
        <Card
          title={`Run ${current.version}`}
          action={(
            <div className="title-actions">
              {versions.length > 1 && <VersionPicker {...{ versions, live }} label="Show" value={current.version} onChange={pick} />}
              {current.status === 'running' && current.by_studio && (
                <button className="secondary small" disabled={busy} onClick={stop}><Square size={14} /> Stop</button>
              )}
            </div>
          )}
        >
          <p className="hint">Started {showStart(current.started)}, {showTime(current.seconds)}{current.note && `. ${current.note}`}</p>
          <ol className="pipeline">
            {current.steps.map((step) => <Step key={step.id} step={step} />)}
          </ol>
          <ErrorMessage>{current.problem}</ErrorMessage>
          {current.learning.length > 0 && (
            <>
              <h3>How the loan model learned</h3>
              <LineChart
                points={current.learning.map(({ step, cost }) => ({ x: step, y: cost }))} fromZero={false}
                showX={(value) => `Step ${Math.round(value).toLocaleString('en-IN')}`} showY={(value) => value.toFixed(2)}
                label="Training cost. Lower means fewer late loans and fewer low-balance days."
              >
                <ReadGraph parts={LEARNING_PARTS}>
                  Do not judge the model by this graph. The final test on new people decides.
                </ReadGraph>
              </LineChart>
            </>
          )}
        </Card>
      )}
      <ErrorMessage>{error}</ErrorMessage>
      <NewRun start={start} disabled={busy || isRunning || wait > 0} {...{ isRunning, wait, timeLimit }} />
    </>
  )
}

function Step({ step }) {
  const Icon = ICONS[step.status]
  return (
    <li className={step.status}>
      <span className="step-icon"><Icon size={16} /></span>
      <div>
        <strong>{step.name}</strong>
        <span>{step.found || step.about}</span>
        {step.status === 'running' && step.progress > 0 && <progress className="light" value={step.progress} max="1" aria-label={step.name} />}
      </div>
      <span className="hint">{step.status === 'waiting' ? '' : showTime(step.seconds)}</span>
    </li>
  )
}

/** The form is made from the settings file of the engine, so a new setting there shows up here. */
function NewRun({ start, disabled, isRunning, wait, timeLimit }) {
  const { run, error } = useAction()
  const [options, setOptions] = useState(null)
  const [values, setValues] = useState(null)
  const { state: feedback } = useLocation() // Comes from the Evaluation page.
  const [note, setNote] = useState(feedback?.note ?? '')
  useEffect(() => {
    run(async () => {
      const loaded = await studio.settings()
      setOptions(loaded)
      setValues(feedback?.settings ?? loaded.full)
    })
  }, [run, feedback])
  if (!options) return <ErrorMessage>{error}</ErrorMessage>

  const { form, full, quick } = options
  const groups = Object.entries(form.properties).map(([id, group]) => {
    const name = (group.$ref ?? group.allOf[0].$ref).split('/').at(-1)
    return { id, title: group.title, fields: Object.entries(form.$defs[name].properties) }
  })
  const fill = (choice) => {
    setValues(choice)
    setNote('') // The feedback is no longer in the form.
  }
  const set = (group, name) => (event) =>
    setValues({ ...values, [group]: { ...values[group], [name]: event.target.value } })
  const changed = (group) => Object.keys(full[group]).filter((name) => Number(values[group][name]) !== full[group][name]).length

  const send = (event) => {
    event.preventDefault()
    const toNumbers = (group) => Object.fromEntries(Object.entries(group).map(([name, value]) => [name, Number(value)]))
    start(Object.fromEntries(Object.entries(values).map(([id, group]) => [id, toNumbers(group)])), note.trim())
  }

  return (
    <Card title="Start a new run" action={(
      <div className="title-actions">
        <button className="secondary small" onClick={() => fill(quick)}>Fill in a quick try</button>
        {isOwnComputer && <button className="secondary small" onClick={() => fill(full)}><RotateCcw size={14} /> Fill in a full run</button>}
      </div>
    )}>
      {feedback && note === feedback.note && <p className="notice">The form is filled in with the feedback from the reviews. Check it, then run.</p>}
      <p>Change anything below, then run. A run never touches the live model. {isOwnComputer ? 'You decide that later, on the Versions page.' : `Runs here use small datasets and stop after ${timeLimit ?? 30} minutes.`}</p>
      <form onSubmit={send}>
        {groups.map(({ id, title, fields }) => (
          <details key={id}>
            <summary>{title} {changed(id) > 0 && <span className="tag">{changed(id)} changed</span>}</summary>
            <div className="settings">
              {fields.map(([name, field]) => (
                <div key={name}>
                  <Field label={field.title} type="number" required min={field.minimum} max={field.maximum}
                    step={field.type === 'integer' ? 1 : 'any'} value={values[id][name]} onChange={set(id, name)} />
                  <p className="hint">{field.description}. {field.minimum.toLocaleString('en-IN')} to {field.maximum.toLocaleString('en-IN')}</p>
                </div>
              ))}
            </div>
          </details>
        ))}
        {isOwnComputer && <Field label="Note, to remember what you tried" maxLength={120} value={note} onChange={(event) => setNote(event.target.value)} />}
        <div className="buttons">
          <button className="primary" disabled={disabled}><Play size={16} /> Run the pipeline</button>
          {isRunning && <span className="hint">One run at a time. Please wait, or stop the current one.</span>}
          {wait > 0 && <span className="hint">You can start the next run in {wait} minute{wait > 1 && 's'}.</span>}
        </div>
      </form>
    </Card>
  )
}
