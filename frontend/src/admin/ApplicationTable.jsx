import { Link } from 'react-router-dom'
import { percent, rupees } from '../api'
import { Table } from '../shared'

const DECISIONS = {
  approved: 'Approved', too_large: 'Above eligible limit', bank_check_needed: 'Bank verification needed',
  lender_policy: 'Declined by lender', lender_offline: 'Lender unavailable',
}

export default function ApplicationTable({ applications }) {
  if (!applications.length) return <p className="hint">No loan requests yet.</p>
  return (
    <Table head={['Name', 'Requested', 'Repaid in tested futures', 'Decision', 'Counter offer']}>
      {applications.map((item) => (
        <tr key={item.id}>
          <th scope="row"><Link to={`/admin/workers/${item.worker_id}`}>{item.worker_name}</Link></th>
          <td>{rupees(item.amount)}</td>
          <td>{percent(item.repay_chance)}</td>
          <td><span className={item.decision === 'approved' ? 'tag good' : 'tag'}>{DECISIONS[item.decision]}</span></td>
          <td>{item.counter_offer ? rupees(item.counter_offer) : '–'}</td>
        </tr>
      ))}
    </Table>
  )
}
