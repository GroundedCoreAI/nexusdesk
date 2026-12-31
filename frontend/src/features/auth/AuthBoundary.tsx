import {Fragment, useEffect, useState, type ReactNode} from 'react';
import {Alert, Button, Spin, Space} from 'antd';
import {announceSession, browserProof, desktopRequest, eventName, forWorkspace, watchSession, workspaceUrl} from '../../shared/api/webSession';
import {token,setToken,restoreWebSession} from '../../shared/api/client';
import { currentWorkspace, eligibleScopes, selectWorkspace, type ConsoleWorkspace } from '../../shared/api/consoleScope';
import {normalizeRoute} from '../../app/hashRouter';
import {t} from '../../i18n';
import {DesktopConsent} from './DesktopConsent';
import {LoginPage} from './LoginPage';
import {InitialPassword} from './InitialPassword';
import {BrandMark} from '../../shared/components/BrandMark';

const destinationKey='nexusdesk-return-route';

export function showLogin(expired=false) {
  if (!forWorkspace() && !desktopRequest()) {
    if (location.hash !== '#/login') sessionStorage.setItem(destinationKey, normalizeRoute(location.hash));
    history.replaceState(null, '', '/login?app=admin#/login');
  }
  if (expired) sessionStorage.setItem('nexusdesk-session-expired','1');
  setToken('');
  window.dispatchEvent(new Event('nexusdesk:login-required'));
}

export function signedOut() {
  showLogin();
  announceSession();
}

export function AuthBoundary({children}:{children:ReactNode}) {
  const [state,setState] = useState<'checking'|'login'|'password'|'desktop'|'ready'|'error'|'denied'>('checking');
  const [revision,retry] = useState(0);
  const [unavailable,setUnavailable] = useState<ConsoleWorkspace[]>([]);
  const [development,setDevelopment] = useState(false);
  const [account,setAccount] = useState('');
  const [identity,setIdentity] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    const {signal} = controller;
    let checking = false;
    async function check() {
      if (checking || signal.aborted) return;
      checking = true;
      try {
        const prior = token();
        const legacy = prior.startsWith('local_') || prior.startsWith('ssow_');
        const explicit = prior && !prior.startsWith('web_') && !legacy && !forWorkspace() && !desktopRequest();
        const credential = explicit ? prior : (await browserProof(signal)) || (legacy && !forWorkspace() && !desktopRequest() ? prior : '');
        if (signal.aborted || prior !== token()) return;
        if (prior.startsWith('web_') && credential && prior !== credential) {
          selectWorkspace();
          location.reload();
          return;
        }
        if (!explicit && credential !== prior) restoreWebSession(credential);
        if (!credential && !development && (prior || desktopRequest() || forWorkspace() || location.hash === '#/login' || !location.hash)) {
          showLogin(!!prior);
          return;
        }
        const response = await fetch('/api/v1/me', {signal, cache:'no-store',
          headers:credential ? {Authorization:'Bearer '+credential} : {}});
        if (signal.aborted || credential !== token()) return;
        if (response.status === 401) {
          showLogin(!!credential);
          return;
        }
        if (response.status === 403) {
          const body = await response.json();
          setState(body.detail === 'default_password_change_required' ? 'password' : 'denied');
          return;
        }
        if (!response.ok) throw Error();
        const me = await response.json();
        if (signal.aborted || credential !== token()) return;
        sessionStorage.removeItem('nexusdesk-session-expired');
        if (desktopRequest()) {
          setAccount(me.name || me.actor);
          setState('desktop');
          return;
        }
        if (forWorkspace()) {
          location.replace(workspaceUrl);
          return;
        }
        const rows = eligibleScopes(me.eligible_workspaces);
        const selected = currentWorkspace();
        if (Array.isArray(me.eligible_workspaces) && ['local','sso'].includes(me.auth_source)) {
          if (!rows.length || (selected && !rows.some(row => row.workspace_id === selected))) {
            setUnavailable(rows);
            setState('denied');
            return;
          }
          if (!selected) selectWorkspace((rows.find(row => row.workspace_id === 'default') ?? rows[0]).workspace_id);
        } else selectWorkspace();
        if (!location.hash || location.hash === '#/login' || location.pathname === '/login') {
          const target = normalizeRoute(sessionStorage.getItem(destinationKey) || '/overview');
          sessionStorage.removeItem(destinationKey);
          history.replaceState(null,'','/#'+(target === '/login' ? '/overview' : target));
        }
        setIdentity(me.session_id || me.actor);
        setState('ready');
      } catch {
        if (!signal.aborted) setState('error');
      } finally { checking = false; }
    }
    const required = () => { controller.abort(); setState('login'); };
    const expired = () => showLogin(true);
    window.addEventListener('nexusdesk:login-required',required);
    window.addEventListener('nexusdesk:session-expired',expired);
    void check();
    const stop = watchSession(check);
    return () => {
      controller.abort();
      stop();
      window.removeEventListener('nexusdesk:login-required',required);
      window.removeEventListener('nexusdesk:session-expired',expired);
    };
  }, [revision, development]);

  function refresh() {
    setState('checking');
    retry(v => v+1);
  }
  useEffect(() => {
    if (state !== 'login') return;
    // Another tab can finish login while this tab is displaying the form.
    const onLogin = (event: StorageEvent) => {
      if (event.key === eventName && event.newValue?.startsWith('login:')) refresh();
    };
    window.addEventListener('storage', onLogin);
    return () => window.removeEventListener('storage', onLogin);
  }, [state]);
  if (state === 'login') return <LoginPage expired={sessionStorage.getItem('nexusdesk-session-expired')==='1'} complete={() => { setDevelopment(!token()); refresh(); }}/>;
  if (state === 'desktop') return <DesktopConsent account={account}/>;
  if (state === 'password') return <InitialPassword/>;
  if (state === 'denied') return <div className="auth-loading"><Space orientation="vertical">
    <Alert type="warning" title={t('permission.noWorkspace')} />
    {unavailable.map(row => <Button key={row.workspace_id} onClick={() => {
      selectWorkspace(row.workspace_id);
      location.replace('/#/overview');
      refresh();
    }}>{row.name}</Button>)}
    <Button onClick={() => showLogin()}>{t('前往登录')}</Button>
  </Space></div>;
  if (state !== 'ready') return <div className="auth-loading"><BrandMark/>{state==='error'
    ? <Alert type="error" showIcon title={t('登录服务暂不可用，请稍后重试')} action={<Button onClick={refresh}>{t('重试')}</Button>}/>
    : <Spin size="large"/>}</div>;
  return <Fragment key={identity}>{children}</Fragment>;
}
