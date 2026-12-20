import { useState } from 'react'
import { rupees } from '../api'

const WIDTH = 620
const HEIGHT = 200
const EDGE = { top: 12, right: 12, bottom: 24, left: 66 }

/** Money left to repay after each week, against an even pace. */
export default function ProgressChart({ loan, debits, days }) {
  const [picked, setPicked] = useState(null)
  const points = [{ day: 0, remaining: loan.due }, ...debits]
  const lastDay = Math.max(days, points.at(-1).day)
  const x = (day) => EDGE.left + (day / lastDay) * (WIDTH - EDGE.left - EDGE.right)
  const y = (value) => HEIGHT - EDGE.bottom - (value / loan.due) * (HEIGHT - EDGE.top - EDGE.bottom)
  const path = points.map(({ day, remaining }, i) => `${i ? 'L' : 'M'}${x(day)},${y(remaining)}`).join('')

  const pick = (event) => {
    const box = event.currentTarget.getBoundingClientRect()
    const position = ((event.clientX - box.left) / box.width) * WIDTH
    setPicked(points.reduce((best, point) => (Math.abs(x(point.day) - position) < Math.abs(x(best.day) - position) ? point : best)))
  }

  return (
    <figure className="chart">
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" onPointerMove={pick} onPointerLeave={() => setPicked(null)}
        aria-label={`${rupees(points.at(-1).remaining)} left to repay after day ${points.at(-1).day}`}
      >
        {[0, loan.due / 2, loan.due].map((value) => (
          <g key={value}>
            <line className="grid" x1={EDGE.left} x2={WIDTH - EDGE.right} y1={y(value)} y2={y(value)} />
            <text x={EDGE.left - 8} y={y(value) + 4} textAnchor="end">{rupees(value)}</text>
          </g>
        ))}
        <text x={x(0)} y={HEIGHT - 6}>Day 0</text>
        <text x={x(days)} y={HEIGHT - 6} textAnchor="end">Day {days}</text>
        <line className="even" x1={x(0)} y1={y(loan.due)} x2={x(days)} y2={y(0)} />
        <path className="past" d={path} />
        {picked && <circle cx={x(picked.day)} cy={y(picked.remaining)} r="5" className="dot" />}
      </svg>
      <figcaption>
        {picked ? <span>Day {picked.day}: {rupees(picked.remaining)} left</span> : (
          <>
            <span><i className="key past" />Left to repay</span>
            <span><i className="key even" />Even pace</span>
          </>
        )}
      </figcaption>
    </figure>
  )
}
