import { api } from '../api'
import { useAction, useServerData } from '../hooks'
import { Card, Choices, ErrorMessage } from '../shared'

const LENDER_MODES = [
  { value: 'automatic', label: 'Uses its rules' }, { value: 'reject', label: 'Rejects' }, { value: 'offline', label: 'Offline' },
]
const BANK_MODES = [{ value: true, label: 'Debits work' }, { value: false, label: 'Debits fail' }]

export default function PartnersPage() {
  const { data: partners, setData: setPartners, error: loadError } = useServerData(api.partners)
  const { run, busy, error } = useAction()
  if (!partners) return <p className="loading">{loadError || 'Loading…'}</p>
  const change = (settings) => run(async () => setPartners(await api.setPartners({ ...partners, ...settings })))

  return (
    <>
      <div className="page-title"><h1>Partners</h1><p className="hint">Simulated. Changes apply to every gig worker.</p></div>
      <ErrorMessage>{error}</ErrorMessage>
      <div className="halves">
        <Card title="Lender">
          <p>Approves or refuses each loan. It receives a signed work portfolio, never the payments.</p>
          <Choices
            label="Lender" options={LENDER_MODES} value={partners.lender_mode} disabled={busy}
            onChange={(value) => change({ lender_mode: value })}
          />
        </Card>
        <Card title="Bank">
          <p>Runs the weekly UPI AutoPay. The money goes straight to the lender, not through Paytm.</p>
          <Choices
            label="Bank" options={BANK_MODES} value={partners.bank_works} disabled={busy}
            onChange={(value) => change({ bank_works: value })}
          />
        </Card>
      </div>
    </>
  )
}
