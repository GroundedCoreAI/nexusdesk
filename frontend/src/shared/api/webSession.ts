// The proof is useless without its matching HttpOnly cookie. Keep it in memory.
const authPath = '/api/v1/auth/web/';
const headers = {'X-NexusDesk-Web':'1'};
export const eventName = 'nexusdesk:web-session';
export function desktopRequest() {
  const params = new URLSearchParams(location.search);
  return location.pathname === '/login' && params.get('app') === 'desktop' ? params.get('request') || 'invalid' : '';
}

export function forWorkspace() {
  return location.pathname === '/login' && !desktopRequest() && new URLSearchParams(location.search).get('app') !== 'admin';
}
export const workspaceUrl = new URL('/workspace/', location.origin);
export const consoleUrl = new URL(import.meta.env.VITE_CONSOLE_URL || '/', location.origin);
if (import.meta.env.DEV) {
  workspaceUrl.port = '5174';
  if (!import.meta.env.VITE_CONSOLE_URL) consoleUrl.port = '5173';
}

export async function browserProof(signal?: AbortSignal): Promise<string> {
  const response = await fetch(authPath + 'session', {headers, signal, cache:'no-store'});
  if (!response.ok) throw Error('session_unavailable');
  return (await response.json()).proof || '';
}

export async function browserLogin(values: {username:string;password:string}) {
  return fetch(authPath + 'login', {
    method:'POST', headers:{...headers,'Content-Type':'application/json'},
    body:JSON.stringify(values),
  });
}

export function announceSession(kind: 'login'|'logout' = 'logout') {
  localStorage.setItem(eventName, kind + ':' + crypto.randomUUID());
}

// Storage events cover same-origin tabs. Vite uses separate ports, so also
// check the shared cookie on focus and periodically while both apps are open.
export function watchSession(check: () => void) {
  const changed = (event: StorageEvent) => { if (event.key === eventName) check(); };
  const restored = (event: PageTransitionEvent) => { if (event.persisted) check(); };
  window.addEventListener('storage', changed);
  window.addEventListener('focus', check);
  window.addEventListener('pageshow', restored);
  const timer = window.setInterval(check, import.meta.env.DEV ? 3500 : 60000);
  return () => {
    clearInterval(timer);
    window.removeEventListener('storage', changed);
    window.removeEventListener('focus', check);
    window.removeEventListener('pageshow', restored);
  };
}

export async function desktopDecision(proof: string, action: 'preview'|'approve'|'deny', signal?: AbortSignal) {
  const response = await fetch('/api/v1/oidc/decision', {
    method: 'POST', signal, cache: 'no-store',
    headers: {...headers, 'Content-Type':'application/json', Authorization:'Bearer ' + proof},
    body: JSON.stringify({handle: desktopRequest(), action}),
  });
  if (!response.ok) throw Error('desktop_request_invalid');
  return await response.json() as {scope?: string; redirect_uri: string};
}
