import { Check, Download, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { percent, rupees } from '../api'
import { useAction } from '../hooks'
import { Card, ErrorMessage, ReadGraph, Row, Table } from '../shared'
import { isOwnComputer, studio } from './api'
import { BarChart, LineChart } from './charts'
import { VersionPicker } from './StudioPage'

const BAR_PARTS = [
  ['Each row', 'one income group, from low to high'],
  ['Longer bar', 'more people earn that much'],
]
const WEEK_PARTS = [
  ['Each point', 'the total income of one week'],
  ['High and low points', 'higher and lower weeks. A fixed EMI does not fit them'],
  ['On the bottom line', 'no money came in that week'],
]

const count = (value) => value.toLocaleString('en-IN')

export default function DatasetsPage() {
  const { versions, current, live, pick } = useOutletContext()
  const { run, error } = useAction()
  const [data, setData] = useState(null)
  const [openId, setOpenId] = useState(null)
  const version = current?.version
  const isReady = current?.steps.find(({ id }) => id === 'checks').status === 'done'
  useEffect(() => {
    let active = true
    setData(null)
    if (isReady) {
      run(async () => {
        const loaded = await studio.data(version)
        if (active) setData(loaded)
      })
    }
    return () => { active = false }
  }, [version, isReady, run])

  if (!current) return <Card>Run the pipeline first. Its datasets will show here.</Card>
  const open = data?.datasets.find(({ id }) => id === openId) ?? data?.datasets[0]
  return (
    <>
      <Card title="Datasets" action={<VersionPicker {...{ versions, live }} label="Used by" value={version} onChange={pick} />}>
        <p>
          We found no public dataset of real daily gig income in India. These people are generated, and matched to the
          published figures below.
        </p>
        <ErrorMessage>{error}</ErrorMessage>
        {!data && !error && <p className="hint">{isReady ? 'Loading…' : 'This run has no checked data yet.'}</p>}
        {data && (
          <Table head={['Dataset', 'Used for', 'Kind', 'People', 'Daily values', 'Fingerprint', ...(isOwnComputer ? ['Download'] : [])]}>
            {data.datasets.map((item) => (
              <tr key={item.id} className={item.id === open.id ? 'chosen' : ''}>
                <th scope="row"><button className="link" onClick={() => setOpenId(item.id)}>{item.name}</button></th>
                <td className="text">{item.used_for}</td>
                <td><span className="tag">{item.for_training ? 'Training' : 'Testing'}</span></td>
                <td>{count(item.people)}</td>
                <td>{count(item.rows)}</td>
                <td><code>{item.fingerprint}</code></td>
                {isOwnComputer && <td><a className="link" href={studio.fileLink(version, item.id)} aria-label={`Download ${item.name}`}><Download size={16} /> CSV</a></td>}
              </tr>
            ))}
          </Table>
        )}
      </Card>

      {data && <OneDataset key={version + open.id} dataset={open} />}

      {data && (
        <>
          <Card title="Data checks">
            <ul className="judged">
              {data.checks.map(({ id, name, passed, note }) => <Judged key={id} {...{ name, passed, note }} />)}
            </ul>
          </Card>
          <Card title="Against published Indian figures">
            <Table head={['Figure', 'Published', 'Generated', 'Difference', 'Source']}>
              {data.published.map(({ name, published, ours, unit, source, link }) => {
                const show = unit === 'rupees' ? rupees : percent
                return (
                  <tr key={name}>
                    <th scope="row">{name}</th>
                    <td>{show(published)}</td>
                    <td>{show(ours)}</td>
                    <td>{percent(ours / published - 1)}</td>
                    <td className="text"><a href={link} target="_blank" rel="noreferrer">{source}</a></td>
                  </tr>
                )
              })}
            </Table>
          </Card>
        </>
      )}
    </>
  )
}

export function Judged({ name, passed, note }) {
  return (
    <li>
      {passed ? <Check size={18} className="good" aria-label="Passed" /> : <X size={18} className="bad" aria-label="Failed" />}
      <span>{name}{note && <span className="hint">{note}</span>}</span>
    </li>
  )
}

function OneDataset({ dataset }) {
  const [position, setPosition] = useState(0)
  const person = dataset.samples[position]
  const weeks = []
  for (let day = 0; day + 7 <= person.daily_income.length; day += 7) {
    weeks.push({ x: day / 7 + 1, y: person.daily_income.slice(day, day + 7).reduce((sum, value) => sum + value, 0) })
  }
  const bars = dataset.income_bars.map(({ from, people }, i, all) => ({
    name: i === all.length - 1 ? `₹${from / 1000}k+` : `₹${from / 1000}–${from / 1000 + 10}k`, count: people,
  }))
  return (
    <Card title={`Inside: ${dataset.name}`}>
      <Table head={['Work', 'People', 'Middle month', 'Paid days a month', 'Essential expenses', 'Paid by']}>
        {dataset.by_work_type.map((kind) => (
          <tr key={kind.name}>
            <th scope="row">{kind.name}</th>
            <td>{count(kind.people)}</td>
            <td>{rupees(kind.middle_month)}</td>
            <td>{kind.paid_days}</td>
            <td>{rupees(kind.living_cost)}</td>
            <td className="text">{kind.paid_by.join(', ')}</td>
          </tr>
        ))}
      </Table>
      <div className="halves dataset-charts">
        <div>
          <h3>Average income a month, number of people</h3>
          <BarChart bars={bars} label="Number of people in each income group" />
          <ReadGraph parts={BAR_PARTS}>
            <strong>Right now:</strong> the largest group earns {bars.reduce((best, bar) => (bar.count > best.count ? bar : best)).name} a month.
          </ReadGraph>
        </div>
        <div>
          <div className="card-title">
            <h3>Look at one person</h3>
            <select value={position} onChange={(event) => setPosition(Number(event.target.value))} aria-label="Person">
              {dataset.samples.map((sample, i) => <option key={sample.person} value={i}>{sample.person}. {sample.work_type}</option>)}
            </select>
          </div>
          <LineChart points={weeks} showX={(week) => `Week ${Math.round(week)}`} showY={rupees} label="Income each week" width={400}>
            <ReadGraph parts={WEEK_PARTS}>
              <strong>Right now:</strong> this person had {weeks.filter(({ y }) => y === 0).length} of {weeks.length} weeks with no income.
            </ReadGraph>
          </LineChart>
          <Row label="Average month" value={rupees(person.month)} />
          <Row label="Essential expenses a month" value={rupees(person.living_cost)} />
        </div>
      </div>
    </Card>
  )
}
