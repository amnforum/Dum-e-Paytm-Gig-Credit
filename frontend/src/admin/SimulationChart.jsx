import { useState } from 'react'
import { percent } from '../api'
import { ReadGraph } from '../shared'

const PARTS = [
  ['Each thin line', 'one possible future of this loan. 100% is all still owed, 0% is fully repaid', 'future'],
  ['Orange line', 'a future where the loan stays open past the final date', 'less'],
  ['Black line', 'the middle future. Half do better and half do worse', 'low'],
  ['Flat part', 'weeks when nothing is taken'],
]

const WIDTH = 520
const HEIGHT = 250
const EDGE = { top: 22, right: 12, bottom: 24, left: 46 }

/** Every line is one possible future of this loan. It ends at zero when the loan is repaid. */
export default function SimulationChart({ paths, middle, plannedWeeks }) {
  const [week, setWeek] = useState(null)
  const weeks = middle.length
  const x = (index) => EDGE.left + (index / weeks) * (WIDTH - EDGE.left - EDGE.right)
  const y = (owed) => HEIGHT - EDGE.bottom - owed * (HEIGHT - EDGE.top - EDGE.bottom)
  const line = (values) => [1, ...values].map((value, i) => `${i ? 'L' : 'M'}${x(i)},${y(value)}`).join('')

  const unpaid = paths.filter((path) => path.at(-1) > 0.001).length

  const pick = (event) => {
    const box = event.currentTarget.getBoundingClientRect()
    const position = ((event.clientX - box.left) / box.width) * WIDTH
    const index = Math.round(((position - EDGE.left) / (WIDTH - EDGE.left - EDGE.right)) * weeks)
    setWeek(Math.min(Math.max(index, 1), weeks))
  }

  return (
    <figure className="chart">
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" onPointerMove={pick} onPointerLeave={() => setWeek(null)}
        aria-label={`Loan left to repay in ${paths.length} possible futures over ${weeks} weeks`}
      >
        {[0, 0.5, 1].map((value) => (
          <g key={value}>
            <line className="grid" x1={EDGE.left} x2={WIDTH - EDGE.right} y1={y(value)} y2={y(value)} />
            <text x={EDGE.left - 8} y={y(value) + 4} textAnchor="end">{percent(value)}</text>
          </g>
        ))}
        {paths.map((path, i) => (
          <path key={i} className={path.at(-1) > 0.001 ? 'future unpaid' : 'future'} d={line(path)} />
        ))}
        <path className="low" d={line(middle)} />
        <line className="today" x1={x(plannedWeeks)} x2={x(plannedWeeks)} y1={EDGE.top - 6} y2={HEIGHT - EDGE.bottom} />
        <text x={x(plannedWeeks) - 6} y={12} textAnchor="end">Planned end</text>
        <text x={x(0)} y={HEIGHT - 6}>Start</text>
        <text x={x(weeks)} y={HEIGHT - 6} textAnchor="end">Week {weeks}</text>
        {week !== null && <line className="cursor" x1={x(week)} x2={x(week)} y1={EDGE.top} y2={HEIGHT - EDGE.bottom} />}
      </svg>
      <figcaption>
        {week === null ? (
          <>
            <span><i className="key future" />Repaid</span>
            <span><i className="key less" />Not repaid</span>
            <span><i className="key low" />Middle future</span>
          </>
        ) : <span>Week {week}: {percent(middle[week - 1])} still owed in the middle future</span>}
      </figcaption>
      <ReadGraph parts={PARTS}>
        <strong>Right now:</strong> {paths.length - unpaid} of the {paths.length} lines drawn here reach 0%. The more lines
        reach it, the lower the risk. The result above counts every tested future.
      </ReadGraph>
    </figure>
  )
}
