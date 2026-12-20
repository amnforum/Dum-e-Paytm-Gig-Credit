import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { DemoChoices } from '../demo'
import { useAction } from '../hooks'
import { Card, ErrorMessage, Field } from '../shared'

/** Signing in, or opening an account when `isNew`. */
export default function LoginPage({ onLogin, isNew, demo }) {
  const { run, busy, error } = useAction()
  const [details, setDetails] = useState({ name: '', city: '', mobile: '', password: '' })
  const field = (name) => ({
    required: true, value: details[name], onChange: (event) => setDetails({ ...details, [name]: event.target.value }),
  })

  const send = (event) => {
    event.preventDefault()
    const mobile = details.mobile.trim()
    run(async () => onLogin(await (isNew ? api.signUp({ ...details, mobile }) : api.login(mobile, details.password))))
  }

  return (
    <div className="login">
      <div className="login-intro">
        <h1>{isNew ? 'Open your Gig Credit account' : 'Sign in to Paytm Gig Credit'}</h1>
        <p>{isNew
          ? 'New to Paytm? Bring the statement of your bank or any UPI app. Your past work counts from the first day.'
          : 'Gig workers see their portfolio and loan. Admins see every account and how the engine decides.'}</p>
        <h2>Just looking? Try the demo</h2>
        <DemoChoices demo={demo} />
      </div>
      <Card>
        <form className="form" onSubmit={send}>
          {isNew && <Field label="Name, as in your bank account" autoComplete="off" {...field('name')} />}
          {isNew && <Field label="City" autoComplete="off" {...field('city')} />}
          <Field label="Mobile number" inputMode="numeric" autoComplete="off" {...field('mobile')} />
          <Field label="Password" type="password" autoComplete={isNew ? 'new-password' : 'off'} {...field('password')} />
          <ErrorMessage>{error}</ErrorMessage>
          <button className="primary" disabled={busy}>{busy ? 'One moment…' : isNew ? 'Open account' : 'Sign In'}</button>
          <Link className="link" to={isNew ? '/login' : '/signup'}>{isNew ? 'I already have an account' : 'I am new here'}</Link>
          <p className="note">This is a prototype. Never enter your real Paytm password here.</p>
        </form>
      </Card>
    </div>
  )
}
