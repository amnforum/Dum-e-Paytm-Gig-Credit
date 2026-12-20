import { useState } from 'react'

const HEIGHT = 200
const EDGE = { top: 12, right: 12, bottom: 24, left: 60 }

/** One line. `points` are {x, y}. */
export function LineChart({ points, showX, showY, label, fromZero = true, width = 620, children }) {
  const [picked, setPicked] = useState(null)
  if (points.length < 2) return <p className="hint">The line appears after the first results.</p>
  const highest = Math.max(...points.map((point) => point.y)) || 1
  const lowest = fromZero ? 0 : Math.min(...points.map((point) => point.y))
  const first = points[0].x
  const last = points.at(-1).x
  const x = (value) => EDGE.left + ((value - first) / (last - first)) * (width - EDGE.left - EDGE.right)
  const y = (value) => HEIGHT - EDGE.bottom - ((value - lowest) / (highest - lowest || 1)) * (HEIGHT - EDGE.top - EDGE.bottom)
  const pick = (event) => {
    const box = event.currentTarget.getBoundingClientRect()
    const position = ((event.clientX - box.left) / box.width) * width
    setPicked(points.reduce((best, point) => (Math.abs(x(point.x) - position) < Math.abs(x(best.x) - position) ? point : best)))
  }
  return (
    <figure className="chart">
      <svg viewBox={`0 0 ${width} ${HEIGHT}`} role="img" aria-label={label} onPointerMove={pick} onPointerLeave={() => setPicked(null)}>
        {[lowest, (lowest + highest) / 2, highest].map((value) => (
          <g key={value}>
            <line className="grid" x1={EDGE.left} x2={width - EDGE.right} y1={y(value)} y2={y(value)} />
            <text x={EDGE.left - 8} y={y(value) + 4} textAnchor="end">{showY(value)}</text>
          </g>
        ))}
        <text x={x(first)} y={HEIGHT - 6}>{showX(first)}</text>
        <text x={x(last)} y={HEIGHT - 6} textAnchor="end">{showX(last)}</text>
        <path className="past" d={points.map((point, i) => `${i ? 'L' : 'M'}${x(point.x)},${y(point.y)}`).join('')} />
        {picked && <circle className="dot" cx={x(picked.x)} cy={y(picked.y)} r="5" />}
      </svg>
      <figcaption>{picked ? `${showX(picked.x)}: ${showY(picked.y)}` : label}</figcaption>
      {children}
    </figure>
  )
}

/** How many people fall in each group. `bars` are {name, count}. */
export function BarChart({ bars, label }) {
  const most = Math.max(...bars.map((bar) => bar.count), 1)
  return (
    <figure className="bars" aria-label={label}>
      {bars.map((bar) => (
        <div key={bar.name} title={`${bar.name}: ${bar.count.toLocaleString('en-IN')} people`}>
          <span>{bar.name}</span>
          <i><b style={{ width: `${(bar.count / most) * 100}%` }} /></i>
          <strong>{bar.count.toLocaleString('en-IN')}</strong>
        </div>
      ))}
    </figure>
  )
}
