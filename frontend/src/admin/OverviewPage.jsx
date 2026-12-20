import { api, percent, rupees } from '../api'
import { useServerData } from '../hooks'
import { Card } from '../shared'
import ApplicationTable from './ApplicationTable'

const REFRESH = 3000
const TOTALS = [
  ['workers', 'Gig workers', String], ['open_loans', 'Open loans', String], ['lent', 'Disbursed', rupees],
  ['collected', 'Collected', rupees], ['remaining', 'Outstanding', rupees],
  ['at_risk', 'Past due 30+ days', (value) => percent(value, 1)],
]

export default function OverviewPage() {
  const { data, error } = useServerData(api.overview, REFRESH)
  if (!data) return <p className="loading">{error || 'Loading…'}</p>
  return (
    <>
      <div className="page-title"><h1>Overview</h1></div>
      <Card className="totals">
        {TOTALS.map(([id, name, show]) => <div key={id}><span>{name}</span><strong>{show(data[id])}</strong></div>)}
      </Card>
      <Card title="Latest loan requests"><ApplicationTable applications={data.applications} /></Card>
    </>
  )
}
