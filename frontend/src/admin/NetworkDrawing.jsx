import { ReadGraph } from '../shared'

const PARTS = [
  ['Left circles', 'the 7 facts that go in, such as new income and account balance'],
  ['Middle circles', 'the 8 steps of thinking. Their single meaning is not important'],
  ['Dark circle', 'the answer that comes out: the share of new income to take'],
  ['Blue line', 'pushes the next circle up', 'more'],
  ['Orange line', 'pushes the next circle down', 'less'],
  ['Thick line', 'a strong connection. A thin line hardly matters'],
  ['Full circle', 'it reacted strongly this week. A pale one reacted little'],
]

const WIDTH = 460
const HEIGHT = 250
const INPUT_X = 150
const HIDDEN_X = 300
const OUTPUT_X = 410
const FAINTEST = 0.06

const spread = (index, count) => 20 + (index * (HEIGHT - 40)) / (count - 1)
const largest = (values) => Math.max(...values.map(Math.abs), 0.001)

/**
 * One person's own neural network, drawn from its real weights. Thicker lines are stronger
 * connections. With `thinking`, the circles show how strongly each part reacted to a payout.
 */
export default function NetworkDrawing({ network, thinking }) {
  const { signals, first, second } = network
  const strongest = largest(first.flat())
  const strongestLast = largest(second)
  const glow = (values, index) => (values ? Math.max(Math.abs(values[index]) / largest(values), FAINTEST) : 0.5)
  const inputY = (index) => spread(index, signals.length)
  const hiddenY = (index) => spread(index, second.length)
  const line = (weight, limit) => ({
    className: weight < 0 ? 'less' : 'more',
    strokeWidth: 0.4 + (Math.abs(weight) / limit) * 2.6,
    opacity: Math.max(Math.abs(weight) / limit, FAINTEST),
  })

  return (
    <figure className="network">
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label="The connections inside this person's AI">
        {first.map((weights, to) => weights.map((weight, from) => (
          <line key={`${to}-${from}`} x1={INPUT_X} y1={inputY(from)} x2={HIDDEN_X} y2={hiddenY(to)} {...line(weight, strongest)} />
        )))}
        {second.map((weight, from) => (
          <line key={from} x1={HIDDEN_X} y1={hiddenY(from)} x2={OUTPUT_X} y2={HEIGHT / 2} {...line(weight, strongestLast)} />
        ))}
        {signals.map((name, index) => (
          <g key={name}>
            <text x={INPUT_X - 14} y={inputY(index) + 4} textAnchor="end">{name}</text>
            <circle cx={INPUT_X} cy={inputY(index)} r="7" className="ring" />
            <circle cx={INPUT_X} cy={inputY(index)} r="7" opacity={glow(thinking?.signals, index)} />
          </g>
        ))}
        {second.map((_, index) => (
          <g key={index}>
            <circle cx={HIDDEN_X} cy={hiddenY(index)} r="8" className="ring" />
            <circle cx={HIDDEN_X} cy={hiddenY(index)} r="8" opacity={glow(thinking?.hidden, index)} />
          </g>
        ))}
        <circle cx={OUTPUT_X} cy={HEIGHT / 2} r="24" className="output" />
        <text x={OUTPUT_X} y={HEIGHT / 2 + 5} textAnchor="middle" className="answer">
          {thinking ? `${Math.round(thinking.share * 100)}%` : 'Share'}
        </text>
      </svg>
      <figcaption>
        <span><i className="key more" />Pushes up</span>
        <span><i className="key less" />Pushes down</span>
      </figcaption>
      <ReadGraph parts={PARTS}>
        {thinking
          ? <><strong>Right now:</strong> the 7 facts went in and {Math.round(thinking.share * 100)}% of the new income came out. </>
          : <><strong>Right now:</strong> this is the AI before any week, so no answer is shown. </>}
        All lines work together, so no single line explains the answer.
      </ReadGraph>
    </figure>
  )
}
