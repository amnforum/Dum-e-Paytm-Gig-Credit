import { Link } from 'react-router-dom'
import { percent, rupees } from '../api'
import { Table } from '../shared'

const DECISIONS = {
  approved: 'Approved', too_large: 'Above safe limit', bank_check_needed: 'Bank must confirm',
  lender_policy: 'Lender rejected', lender_offline: 'Lender offline',
}

export default function ApplicationTable({ applications }) {
  if (!applications.length) return <p className="hint">No loan requests yet.</p>
  return (
    <Table head={['Name', 'Asked for', 'Repaid in tested futures', 'Decision', 'Offered instead']}>
      {applications.map((item) => (
        <tr key={item.id}>
          <th scope="row"><Link to={`/admin/workers/${item.worker_id}`}>{item.worker_name}</Link></th>
          <td>{rupees(item.amount)}</td>
          <td>{percent(item.repay_chance)}</td>
          <td><span className={item.decision === 'approved' ? 'tag good' : 'tag bad'}>{DECISIONS[item.decision]}</span></td>
          <td>{item.counter_offer ? rupees(item.counter_offer) : '–'}</td>
        </tr>
      ))}
    </Table>
  )
}
