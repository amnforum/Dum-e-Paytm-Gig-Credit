import { useState } from 'react'
import { rupees } from './api'
import { ReadGraph } from './shared'

const PARTS = [
  ['Left side', 'money already earned in past months', 'past'],
  ['Right side', 'what happened next to workers with a similar past. Each thin line is one of them', 'future'],
  ['Black line', 'a careful estimate. About 9 in 10 earn more than this', 'low'],
  ['Dashed line', 'essential expenses. Income above it can repay a loan', 'living'],
]

const WIDTH = 520
const HEIGHT = 210
const EDGE = { top: 22, right: 12, bottom: 24, left: 66 }

/** Past monthly income, then the futures of similar workers, with the low estimate marked. */
export default function IncomeChart({ profile, monthlyLiving }) {
  const [month, setMonth] = useState(null)
  const past = profile.monthly_history
  const { paths, low, middle } = profile.monthly_futures
  const months = past.length + low.length
  const highest = Math.max(...past, ...paths.flat(), monthlyLiving)
  const top = Math.ceil(highest / 10000) * 10000

  const x = (index) => EDGE.left + (index / (months - 1)) * (WIDTH - EDGE.left - EDGE.right)
  const y = (value) => HEIGHT - EDGE.bottom - (value / top) * (HEIGHT - EDGE.top - EDGE.bottom)
  const line = (values, start) => values.map((value, i) => `${i ? 'L' : 'M'}${x(start + i)},${y(value)}`).join('')
  const fromToday = (values) => [past.at(-1), ...values]
  const today = past.length - 1

  const findMonth = (event) => {
    const box = event.currentTarget.getBoundingClientRect()
    const position = ((event.clientX - box.left) / box.width) * WIDTH
    const index = Math.round(((position - EDGE.left) / (WIDTH - EDGE.left - EDGE.right)) * (months - 1))
    setMonth(Math.min(Math.max(index, 0), months - 1))
  }

  return (
    <figure className="chart">
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" onPointerMove={findMonth} onPointerLeave={() => setMonth(null)}
        aria-label={`Monthly income. The low estimate for next month is ${rupees(low[0])}.`}
      >
        {[0, top / 2, top].map((value) => (
          <g key={value}>
            <line className="grid" x1={EDGE.left} x2={WIDTH - EDGE.right} y1={y(value)} y2={y(value)} />
            <text x={EDGE.left - 8} y={y(value) + 4} textAnchor="end">{rupees(value)}</text>
          </g>
        ))}
        {paths.map((path, i) => <path key={i} className="future" d={line(fromToday(path), today)} />)}
        <line className="living" x1={EDGE.left} x2={WIDTH - EDGE.right} y1={y(monthlyLiving)} y2={y(monthlyLiving)} />
        <path className="past" d={line(past, 0)} />
        <path className="low" d={line(fromToday(low), today)} />
        <line className="today" x1={x(today)} x2={x(today)} y1={EDGE.top - 6} y2={HEIGHT - EDGE.bottom} />
        <text x={x(today) - 6} y={12} textAnchor={past.length > 2 ? 'end' : 'start'}>{past.length > 2 && `Past ${past.length} months`}</text>
        <text x={x(today) + 6} y={12}>Next 6 months</text>
        <text className="value" x={x(today) - 8} y={y(past[today]) - 8} textAnchor="end">{rupees(past[today])}</text>
        <text className="value" x={WIDTH - EDGE.right} y={y(low.at(-1)) - 8} textAnchor="end">{rupees(low.at(-1))}</text>
        {month !== null && <line className="cursor" x1={x(month)} x2={x(month)} y1={EDGE.top} y2={HEIGHT - EDGE.bottom} />}
      </svg>
      <figcaption>
        {month === null ? (
          <>
            <span><i className="key past" />Earned</span>
            <span><i className="key future" />Workers with a similar past</span>
            <span><i className="key low" />Low estimate, 9 in 10 beat it</span>
            <span><i className="key living" />Essential expenses, {rupees(monthlyLiving)}</span>
          </>
        ) : month <= today ? (
          <span>{today - month === 0 ? 'Latest month' : `${today - month} months ago`}: earned {rupees(past[month])}</span>
        ) : (
          <span>
            Month {month - today} ahead: low {rupees(low[month - today - 1])}, middle {rupees(middle[month - today - 1])}
          </span>
        )}
      </figcaption>
      <ReadGraph parts={PARTS}>
        <strong>Right now:</strong> the careful estimate for next month is {rupees(low[0])}, and essential expenses are {rupees(monthlyLiving)}.{' '}
        {low[0] < monthlyLiving ? 'So repayments stay flexible and follow the income.' : 'The estimate covers them.'}
      </ReadGraph>
    </figure>
  )
}
