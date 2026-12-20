const csrfToken = () => document.cookie.match(/csrftoken=([^;]+)/)?.[1] ?? ''

/** Send a request and turn any problem into a plain message. */
export async function request(url, options, unreachable) {
  const response = await fetch(url, options).catch(() => {
    throw new Error(unreachable)
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Something went wrong. Please try again.')
  }
  return data
}

function call(path, method = 'GET', body) {
  const isFile = body instanceof FormData
  return request(`/api/${path}`, {
    method,
    headers: { 'X-CSRFToken': csrfToken(), ...(isFile ? {} : { 'Content-Type': 'application/json' }) },
    body: isFile ? body : body && JSON.stringify(body),
  }, 'Cannot reach the server. Check that it is running.')
}

export const api = {
  session: () => call('session'),
  login: (mobile, password) => call('session/login', 'POST', { mobile, password }),
  signUp: (details) => call('session/signup', 'POST', details),
  openDemo: (role) => call('session/demo', 'POST', { role }),
  logout: () => call('session/logout', 'POST'),

  myCredit: () => call('worker'),
  addStatement: (file) => {
    const form = new FormData()
    form.append('file', file)
    return call('worker/statements', 'POST', form)
  },
  deleteMyData: () => call('worker/statements', 'DELETE'),
  checkIncome: () => call('worker/income', 'POST', { consent: true }),
  tryAmount: (amount) => call('worker/plans', 'POST', { amount }),
  applyForLoan: (amount) => call('worker/applications', 'POST', { amount }),
  setAutoPay: (on) => call('worker/autopay', 'POST', { on }),
  skipWeek: () => call('worker/skip', 'POST'),
  payNow: (amount) => call('worker/payments', 'POST', { amount }),
  showDemoStage: (stage) => call('worker/demo-stage', 'POST', { stage }),
  nextDemoWeek: (scenario) => call('worker/demo-week', 'POST', { scenario }),
  ask: (text) => call('worker/questions', 'POST', { text }),

  overview: () => call('admin/overview'),
  workers: () => call('admin/workers'),
  worker: (id) => call(`admin/workers/${id}`),
  passDays: (id, scenario, days) => call(`admin/workers/${id}/days`, 'POST', { scenario, days }),
  risk: (id) => call(`admin/workers/${id}/risk`),
  simulate: (id, amount) => call(`admin/workers/${id}/simulation`, 'POST', { amount }),
  feedback: () => call('admin/feedback'),
  review: (id, verdict) => call(`admin/decisions/${id}/review`, 'PUT', { verdict }),
  partners: () => call('admin/partners'),
  setPartners: (settings) => call('admin/partners', 'PUT', settings),
  proof: () => call('admin/proof'),
  versions: () => call('admin/versions'),
  versionData: (version) => call(`admin/versions/${version}/data`),
}

export const rupees = (value) => `₹${Math.round(value).toLocaleString('en-IN')}`
export const showDate = (value) => new Date(`${value}T00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })
export const percent = (value, digits = 0) => `${(value * 100).toFixed(digits)}%`
