import { Trash2, Upload } from 'lucide-react'
import { api, showDate } from '../api'
import { Card, Row } from '../shared'

/** The payment history we have, and a way to add more from any bank or UPI app. */
export default function HistoryCard({ history, setCredit, run, busy }) {
  const add = (event) => {
    const [file] = event.target.files
    event.target.value = ''
    if (file) run(async () => setCredit(await api.addStatement(file)))
  }
  return (
    <Card id="your-history" title="Your payment history">
      {history ? (
        <>
          <Row label="Payments read" value={history.payments.toLocaleString('en-IN')} />
          <Row label="From" value={`${showDate(history.from)} to ${showDate(history.to)}`} />
          <Row label="Comes from" value={history.origins.join(', ')} />
          <Row label="Confirmed by your bank" value={history.bank_confirmed ? 'Yes' : 'Not yet'} />
        </>
      ) : (
        <p>You are new here, so we have no payments of yours yet. Add a statement from your bank or any UPI app.</p>
      )}
      <div className="buttons">
        <label className={`secondary small file ${busy ? 'busy' : ''}`}>
          <Upload size={16} /> {history ? 'Add another account' : 'Add a statement'}
          <input type="file" accept=".csv,.xlsx,.txt" disabled={busy} onChange={add} />
        </label>
        {history && (
          <button className="link" disabled={busy} onClick={() => run(async () => setCredit(await api.deleteMyData()))}>
            <Trash2 size={16} /> Delete my history
          </button>
        )}
      </div>
      <p className="hint">CSV or Excel, last 6 months. The same payment in two files is counted once.</p>
    </Card>
  )
}
