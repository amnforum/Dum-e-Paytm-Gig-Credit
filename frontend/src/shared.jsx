import { Info, LogOut, UserRound } from 'lucide-react'
import { Link } from 'react-router-dom'

const LOGO = 'https://pwebassets.paytm.com/commonwebassets/paytmweb/header/images/logo_new.svg'

export function Header({ user, onLogout, home, children }) {
  return (
    <header className="header">
      <div className="header-inner">
        <Link to={home} className="logo"><img src={LOGO} alt="Paytm" /></Link>
        {children}
        {user ? (
          <div className="account">
            <span className="avatar"><UserRound size={16} /></span>
            <span className="account-name">{user.name}</span>
            <button className="icon-button" onClick={onLogout} aria-label="Sign out" title="Sign out">
              <LogOut size={18} />
            </button>
          </div>
        ) : (
          <Link to="/login" className="sign-in"><span className="avatar"><UserRound size={16} /></span>Sign In</Link>
        )}
      </div>
    </header>
  )
}

export function Card({ id, title, action, children, className = '' }) {
  return (
    <section id={id} className={`card ${className}`}>
      {title && <div className="card-title"><h2>{title}</h2>{action}</div>}
      {children}
    </section>
  )
}

export function Row({ label, value }) {
  return <div className="row"><span>{label}</span><strong>{value}</strong></div>
}

export function Field({ label, ...input }) {
  return <label className="field"><span>{label}</span><input {...input} /></label>
}

export function ErrorMessage({ children }) {
  return children ? <p className="error" role="alert">{children}</p> : null
}

export function Choices({ label, options, value, onChange, disabled }) {
  return (
    <div className="choices" role="group" aria-label={label}>
      {options.map((option) => (
        <button
          type="button"
          key={option.value}
          aria-pressed={option.value === value}
          disabled={disabled}
          onClick={() => onChange(option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  )
}

/**
 * The info icon under a graph. `parts` are [what you see, what it means, class of its line in the legend].
 * The children say what this graph shows right now.
 */
export function ReadGraph({ title = 'How to read this graph', parts, children }) {
  return (
    <details className="read-graph">
      <summary><Info size={16} aria-hidden="true" /> {title}</summary>
      <ul>
        {parts.map(([see, meaning, line]) => (
          <li key={see}>{line && <i className={`key ${line}`} />}<strong>{see}:</strong> {meaning}</li>
        ))}
      </ul>
      {children && <p>{children}</p>}
    </details>
  )
}

export function Table({ head, children }) {
  return (
    <div className="table-scroll">
      <table>
        <thead><tr>{head.map((name) => <th scope="col" key={name}>{name}</th>)}</tr></thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  )
}
