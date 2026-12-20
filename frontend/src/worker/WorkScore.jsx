import { Card } from '../shared'

/** What makes the worker's income strong, in three simple parts. */
export default function WorkScore({ score }) {
  return (
    <Card id="work-score" title="Your work score">
      <p className="score"><strong>{score.total}</strong> out of 100</p>
      {Object.entries(score.parts).map(([name, value]) => (
        <div className="score-part" key={name}>
          <div className="row"><span>{name}</span><strong>{value}</strong></div>
          <progress value={value} max="100" aria-label={name} />
        </div>
      ))}
      <p className="hint">The score helps you understand your income. Your limit comes from testing the loan itself.</p>
    </Card>
  )
}
