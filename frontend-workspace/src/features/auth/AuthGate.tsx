import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { ApiError, bindProfile, logout, me, setToken, storeConversation, token, type Me } from '../../shared/api/client';
import { LoginPage } from '../login/LoginPage';

type State = 'checking' | 'login' | 'ready' | 'error';

/**
 * Authentication gate.
 *
 * The local session is a one-hour bearer token with no refresh path, so the gate
 * re-validates it against `/api/v1/me` on every mount and whenever the API layer
 * reports a 401. A 403 `default_password_change_required` cannot be resolved from
 * the workspace (password change is intentionally out of scope here), so it is
 * surfaced as a blocking notice instead of a dead end.
 */
export function AuthGate({ children }: { children: (current: Me, signOut: () => Promise<void>) => ReactNode }) {
  const [state, setState] = useState<State>(() => (token() ? 'checking' : 'login'));
  const [current, setCurrent] = useState<Me | null>(null);
  const [expired, setExpired] = useState(false);
  const [blocked, setBlocked] = useState('');
  const [revision, setRevision] = useState(0);

  const check = useCallback(async (signal: AbortSignal) => {
    if (!token()) {
      setState('login');
      return;
    }
    setState('checking');
    try {
      const profile = await me();
      if (signal.aborted) return;
      bindProfile(profile);
      setCurrent(profile);
      setBlocked('');
      setExpired(false);
      setState('ready');
      if (window.location.hash === '#/login') {
        window.history.replaceState(null, '', '#/');
      }
    } catch (cause) {
      if (signal.aborted) return;
      if (cause instanceof ApiError && cause.status === 401) {
        setExpired(true);
        setState('login');
        return;
      }
      if (cause instanceof ApiError && cause.code === 'default_password_change_required') {
        setBlocked('当前账号需要先修改初始密码，请前往管理端完成修改后再登录工作空间。');
        setState('error');
        return;
      }
      setBlocked('登录服务暂时不可用，请稍后重试。');
      setState('error');
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void check(controller.signal);
    return () => controller.abort();
  }, [check, revision]);

  useEffect(() => {
    const onExpired = () => {
      setCurrent(null);
      setExpired(true);
      setState('login');
    };
    window.addEventListener('nexusdesk:session-expired', onExpired);
    return () => window.removeEventListener('nexusdesk:session-expired', onExpired);
  }, []);

  if (state === 'login') {
    return <LoginPage expired={expired} onSuccess={() => setRevision(value => value + 1)} />;
  }
  if (state === 'error') {
    return (
      <main className="gate">
        <p role="alert">{blocked}</p>
        <button type="button" onClick={() => setRevision(value => value + 1)}>重试</button>
      </main>
    );
  }
  if (state === 'checking' || !current) {
    return <main className="gate"><p>正在验证登录状态…</p></main>;
  }
  async function signOut() {
    try {
      await logout();
    } catch (cause) {
      if (!(cause instanceof ApiError) || cause.status !== 401) throw cause;
    }
    setToken('');
    storeConversation(null);
    setCurrent(null);
    setExpired(false);
    window.history.replaceState(null, '', '#/login');
    setState('login');
  }

  return <>{children(current, signOut)}</>;
}
