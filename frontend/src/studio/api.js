import { api, request } from '../api'

// Training runs only on your own computer. The public website shows the saved results.
export const canTrain = ['localhost', '127.0.0.1'].includes(window.location.hostname)

// The same host name as the portal, so that the browser sends the portal's sign-in too.
const STUDIO = `${window.location.protocol}//${window.location.hostname}:8001`

const call = (path, method = 'GET', body) =>
  request(`${STUDIO}/${path}`, {
    method,
    credentials: 'include',
    headers: body && { 'Content-Type': body instanceof File ? 'text/csv' : 'application/json' },
    body: body instanceof File ? body : body && JSON.stringify(body),
  }, 'The Model Studio is not running. Start it in a second terminal with: .venv\\Scripts\\python backend\\studio')

export const studio = {
  settings: () => call('settings'),
  versions: canTrain ? () => call('versions') : api.versions,
  start: (settings, note) => call('versions', 'POST', { settings, note }),
  stop: (version) => call(`versions/${version}/stop`, 'POST'),
  putLive: (version, reason) => call(`versions/${version}/live`, 'POST', { reason }),
  remove: (version) => call(`versions/${version}`, 'DELETE'),
  data: canTrain ? (version) => call(`versions/${version}/data`) : api.versionData,
  tryPerson: (version, trial) => call(`versions/${version}/try`, 'POST', trial),
  checkFile: (version, file) => call(`versions/${version}/check-file`, 'POST', file),
  fileLink: (version, dataset) => `${STUDIO}/versions/${version}/data/${dataset}.csv`,
}

export const showTime = (seconds) => (seconds < 60 ? `${seconds} s` : `${Math.floor(seconds / 60)} min ${seconds % 60} s`)
export const showStart = (time) => new Date(time).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })
