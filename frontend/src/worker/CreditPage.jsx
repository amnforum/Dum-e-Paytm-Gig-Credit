import { useState } from 'react'
import { api } from '../api'
import { THINKING } from '../banker/lines'
import { useAction, useServerData } from '../hooks'
import { ErrorMessage } from '../shared'
import LimitStep from './LimitStep'
import ConnectStep from './ConnectStep'
import DemoStory from './DemoStory'
import LoanView from './LoanView'

const STEPS = [['connect', 'Your work'], ['limit', 'Your limit'], ['loan', 'Weekly AutoPay']]
const REFRESH = 3000

export default function CreditPage({ demoRole }) {
  const { data: credit, setData: setCredit, error: loadError } = useServerData(api.myCredit, REFRESH)
  const { run, busy, error } = useAction()
  const [language, setLanguage] = useState('hi')
  const [wantsNewLoan, setWantsNewLoan] = useState(false)

  if (!credit) return <p className="loading">{loadError || 'Loading…'}</p>

  const stage = credit.stage === 'repaid' ? (wantsNewLoan ? 'connect' : 'loan') : credit.stage
  // Every step shows the banker. While the server works, the banker thinks.
  const banker = (line) => ({ ...(busy ? THINKING : line), language, setLanguage })
  const shared = { credit, setCredit, run, busy, banker }
  const currentStep = STEPS.findIndex(([id]) => id === stage)

  return (
    <>
      <div className="page-title">
        <h1>Paytm Gig Credit</h1>
        <ol className="steps">
          {STEPS.map(([id, name], index) => (
            <li key={id} className={index < currentStep ? 'done' : ''} aria-current={id === stage ? 'step' : undefined}>
              <span>{index + 1}</span>{name}
            </li>
          ))}
        </ol>
      </div>
      {demoRole && <DemoStory {...{ stage, credit, busy }} role={demoRole} onJump={(to) => run(async () => setCredit(await api.showDemoStage(to)))} />}
      <ErrorMessage>{error}</ErrorMessage>
      {stage === 'connect' && <ConnectStep {...shared} />}
      {stage === 'limit' && <LimitStep key={credit.profile.safe_limit} {...shared} />}
      {stage === 'loan' && <LoanView {...shared} isDemo={Boolean(demoRole)} onNewLoan={() => setWantsNewLoan(true)} />}
    </>
  )
}
