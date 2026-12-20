import { BadgeCheck } from 'lucide-react'
import { rupees } from '../api'
import IncomeChart from '../IncomeChart'
import { Card, Row } from '../shared'

/** The worker's proof of income: what they earn, from whom, and how it may continue. */
export default function WorkProfile({ profile }) {
  return (
    <Card id="work-profile" title="Your work portfolio" action={<BadgeCheck size={22} className="good" />}>
      <IncomeChart profile={profile} monthlyLiving={profile.monthly_living_cost} />
      <Row label="Kind of work" value={profile.work_type} />
      <Row label="Days of work history" value={profile.days_seen} />
      <Row label="Average earnings a month" value={rupees(profile.monthly_income)} />
      {Object.entries(profile.by_source).map(([name, total]) => (
        <Row key={name} label={`Paid by ${name}`} value={rupees(total)} />
      ))}
      {profile.not_counted > 0 && (
        <Row label="Money in that is not work income" value={`${profile.not_counted} payments left out`} />
      )}
    </Card>
  )
}
