import { useNavigate } from 'react-router-dom'
import { api, rupees } from '../api'
import { useServerData } from '../hooks'
import { Card, Table } from '../shared'

const REFRESH = 5000

export default function WorkersPage() {
  const { data: workers, error } = useServerData(api.workers, REFRESH)
  const navigate = useNavigate()
  if (!workers) return <p className="loading">{error || 'Loading…'}</p>

  return (
    <>
      <div className="page-title"><h1>Gig workers</h1><p className="hint">New people join on the sign-up page.</p></div>
      <Card>
        <Table head={['Name', 'Work', 'Mobile', 'Income a month', 'Eligible limit', 'Outstanding', 'Status']}>
          {workers.map((worker) => (
            <tr key={worker.id} className="clickable" onClick={() => navigate(`/admin/workers/${worker.id}`)}>
              <th scope="row"><button className="link">{worker.name}</button></th>
              <td>{worker.work_type ?? 'Not shared'}</td>
              <td>{worker.mobile}</td>
              <td>{worker.monthly_income === null ? 'Not shared' : rupees(worker.monthly_income)}</td>
              <td>{worker.safe_limit === null ? '–' : rupees(worker.safe_limit)}</td>
              <td>{worker.loan ? (worker.loan.remaining ? rupees(worker.loan.remaining) : 'Repaid') : '–'}</td>
              <td>{worker.account_status ? <span className={`tag ${worker.account_status === 'Standard' ? 'good' : 'bad'}`}>{worker.account_status}</span> : '–'}</td>
            </tr>
          ))}
        </Table>
      </Card>
    </>
  )
}
