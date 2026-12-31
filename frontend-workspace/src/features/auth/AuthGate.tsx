import {useEffect, useState, type ReactNode} from 'react';
import {ApiError, bindProfile, logout, me, setToken, storeConversation, token, type Me} from '../../shared/api/client';
import {announceSession, browserProof, consoleUrl, watchSession} from '../../../../frontend/src/shared/api/webSession';
import copy from './zh-CN.json';

const destinationKey = 'nexusdesk-workspace-return';

function login() {
  if (location.hash && location.hash !== '#/login') sessionStorage.setItem(destinationKey, location.hash);
  const target = new URL('/login?app=workspace', consoleUrl);
  location.replace(target);
}

export function AuthGate({children}: {children: (current: Me, signOut: () => Promise<void>) => ReactNode}) {
  const [current, setCurrent] = useState<Me | null>(null);
  const [error, setError] = useState('');
  const [revision, retry] = useState(0);

  useEffect(() => {
    let stopped = false;
    let checking = false;
    async function check() {
      if (stopped || checking) return;
      checking = true;
      try {
        const proof = await browserProof();
        if (stopped) return;
        if (!proof) { login(); return; }
        if (token() && token() !== proof) { location.reload(); return; }
        setToken(proof);
        const profile = await me();
        if (stopped || proof !== token()) return;
        bindProfile(profile);
        const target = sessionStorage.getItem(destinationKey);
        sessionStorage.removeItem(destinationKey);
        if (!location.hash || location.hash === '#/login') {
          history.replaceState(null, '', target?.startsWith('#/') ? target : '#/');
        }
        setError('');
        setCurrent(profile);
      } catch (cause) {
        if (stopped) return;
        if (cause instanceof ApiError && (cause.status === 401 || cause.code === 'default_password_change_required')) {
          login();
          return;
        }
        setError(cause instanceof ApiError && cause.status === 403 ? copy.denied : copy.unavailable);
      } finally { checking = false; }
    }
    void check();
    const stop = watchSession(check);
    window.addEventListener('nexusdesk:session-expired', login);
    return () => {
      stopped = true;
      stop();
      window.removeEventListener('nexusdesk:session-expired', login);
    };
  }, [revision]);

  async function signOut() {
    try { await logout(); }
    catch (cause) { if (!(cause instanceof ApiError) || cause.status !== 401) throw cause; }
    storeConversation(null);
    setToken('');
    setCurrent(null);
    announceSession();
    history.replaceState(null, '', '#/');
    login();
  }

  if (error) return <main className="gate">
    <p role="alert">{error}</p>
    <button type="button" onClick={() => retry(v => v+1)}>{copy.retry}</button>
    <a href={consoleUrl.href}>{copy.console}</a>
    <button type="button" onClick={() => void signOut().catch(() => setError(copy.logoutError))}>{copy.logout}</button>
  </main>;
  if (!current) return <main className="gate"><p>{copy.checking}</p></main>;
  return <>{children(current, signOut)}</>;
}
