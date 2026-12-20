import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { useServerData } from '../hooks'
import { ErrorMessage } from '../shared'
import { studio } from './api'

const PAGES = [['pipeline', 'Pipeline'], ['datasets', 'Datasets'], ['versions', 'Versions'], ['evaluation', 'Evaluation'], ['try', 'Try a model']]
const REFRESH = 2000

/** Frame of the Model Studio. Its pages share the list of versions and the one that is picked. */
export default function StudioPage() {
  const { data, setData, error } = useServerData(studio.versions, REFRESH)
  const [picked, setPicked] = useState(null)
  const reload = async () => setData(await studio.versions())
  const versions = data?.versions ?? []
  const current = versions.find(({ version }) => version === picked) ?? versions[0]

  return (
    <>
      <div className="page-title">
        <h1>Model Studio</h1>
        <nav className="choices" aria-label="Model Studio">
          {PAGES.map(([path, name]) => <NavLink key={path} to={path}>{name}</NavLink>)}
        </nav>
      </div>
      {!data && <ErrorMessage>{error}</ErrorMessage>}
      {data && <Outlet context={{ live: data.live, versions, current, pick: setPicked, reload }} />}
    </>
  )
}

export function VersionPicker({ versions, live, value, onChange, label }) {
  return (
    <label className="field inline">
      <span>{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        {versions.map(({ version, note }) => (
          <option key={version} value={version}>{version}{version === live ? ' (live)' : ''}{note ? `, ${note}` : ''}</option>
        ))}
      </select>
    </label>
  )
}
