const accessTokenKey = 'medtrace.access_token'
const verifierKey = 'medtrace.pkce_verifier'
const stateKey = 'medtrace.oauth_state'

const authDomain = (import.meta.env.VITE_COGNITO_DOMAIN || '').replace(/\/+$/, '')
const clientId = import.meta.env.VITE_COGNITO_CLIENT_ID || ''
const redirectUri = import.meta.env.VITE_COGNITO_REDIRECT_URI || `${window.location.origin}/auth/callback`
const logoutUri = import.meta.env.VITE_COGNITO_LOGOUT_URI || window.location.origin

export function isCognitoConfigured() {
  return Boolean(authDomain && clientId)
}

function randomVerifier() {
  const bytes = crypto.getRandomValues(new Uint8Array(32))
  return btoa(String.fromCharCode(...bytes))
    .replace(/\+/g, '-')
    .replace(/\//g, '_')
    .replace(/=+$/, '')
}

async function challengeFor(verifier: string) {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(verifier))
  return btoa(String.fromCharCode(...new Uint8Array(digest)))
    .replace(/\+/g, '-')
    .replace(/\//g, '_')
    .replace(/=+$/, '')
}

export async function beginSignIn() {
  if (!isCognitoConfigured()) throw new Error('Cognito sign-in is not configured for this frontend.')
  const verifier = randomVerifier()
  const state = randomVerifier()
  sessionStorage.setItem(verifierKey, verifier)
  sessionStorage.setItem(stateKey, state)
  const challenge = await challengeFor(verifier)
  const query = new URLSearchParams({
    client_id: clientId,
    response_type: 'code',
    scope: 'openid email profile',
    redirect_uri: redirectUri,
    state,
    code_challenge_method: 'S256',
    code_challenge: challenge,
  })
  window.location.assign(`${authDomain}/oauth2/authorize?${query}`)
}

export async function completeSignIn() {
  if (!isCognitoConfigured()) throw new Error('Cognito sign-in is not configured for this frontend.')
  const query = new URLSearchParams(window.location.search)
  const code = query.get('code')
  if (!code && !query.has('error')) return false
  const expectedState = sessionStorage.getItem(stateKey)
  const verifier = sessionStorage.getItem(verifierKey)
  if (query.has('error')) throw new Error('Cognito sign-in was not completed.')
  if (!expectedState || query.get('state') !== expectedState || !verifier) {
    throw new Error('The Cognito sign-in response could not be verified.')
  }
  const body = new URLSearchParams({
    grant_type: 'authorization_code',
    client_id: clientId,
    code: code || '',
    redirect_uri: redirectUri,
    code_verifier: verifier,
  })
  const response = await fetch(`${authDomain}/oauth2/token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body,
  })
  if (!response.ok) throw new Error('Cognito could not exchange the sign-in code.')
  const tokens = await response.json() as { access_token?: string }
  if (!tokens.access_token) throw new Error('Cognito did not return an access token.')
  sessionStorage.setItem(accessTokenKey, tokens.access_token)
  sessionStorage.removeItem(verifierKey)
  sessionStorage.removeItem(stateKey)
  window.history.replaceState({}, document.title, window.location.pathname)
  return true
}

export function getAccessToken() {
  return sessionStorage.getItem(accessTokenKey)
}

export function getTokenRoles(token: string) {
  try {
    const payload = token.split('.')[1]
    if (!payload) return []
    const normalized = payload.replace(/-/g, '+').replace(/_/g, '/')
    const claims = JSON.parse(atob(normalized)) as { 'cognito:groups'?: string[] }
    return claims['cognito:groups'] || []
  } catch {
    return []
  }
}

export function signOut() {
  sessionStorage.removeItem(accessTokenKey)
  sessionStorage.removeItem(verifierKey)
  sessionStorage.removeItem(stateKey)
  if (!isCognitoConfigured()) return
  const query = new URLSearchParams({
    client_id: clientId,
    logout_uri: logoutUri,
  })
  window.location.assign(`${authDomain}/logout?${query}`)
}
