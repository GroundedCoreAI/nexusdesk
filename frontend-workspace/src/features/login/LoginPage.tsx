import { useState } from 'react';
import {
  ArrowRightOutlined, EyeInvisibleOutlined, EyeOutlined, LockOutlined, UserOutlined,
} from '@ant-design/icons';
import copy from './zh-CN.json';
import illustration from './workspace-illustration.webp';
import { ApiError, login, rememberUsername, rememberedUsername, setToken } from '../../shared/api/client';
import './login.css';

/** Backend error codes the login form can explain. Anything else falls back to a generic message. */
const loginErrors: Record<string, string> = {
  invalid_local_credentials: '账号或密码不正确，请重新输入。',
  local_login_rate_limited: '登录尝试过于频繁，请 15 分钟后再试。',
  invalid_local_username: '账号格式不正确。',
  invalid_local_session: '登录状态已失效，请重新登录。',
  database_unavailable: '登录服务暂时不可用，请稍后重试。',
};

export function LoginPage({ expired, onSuccess }: { expired: boolean; onSuccess: () => void }) {
  const [username, setUsername] = useState(rememberedUsername());
  const [password, setPassword] = useState('');
  const [passwordVisible, setPasswordVisible] = useState(false);
  const [remember, setRemember] = useState(Boolean(rememberedUsername()));
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(expired ? '登录状态已过期，请重新登录。' : '');

  async function submit() {
    const account = username.trim();
    if (!account || !password || submitting) return;
    setSubmitting(true);
    setError('');
    try {
      const result = await login(account, password);
      setToken(result.access_token);
      rememberUsername(remember ? account : '');
      setPassword('');
      onSuccess();
    } catch (cause) {
      const code = cause instanceof ApiError ? cause.code : '';
      setError(loginErrors[code] ?? '登录失败，请稍后重试。');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="workspace-login">
      <aside className="login-story" aria-labelledby="login-story-title">
        <div className="login-brand">
          <span className="login-brand-mark" aria-hidden="true">N</span>
          <strong>{copy.brand}</strong>
        </div>
        <div className="login-story-copy">
          <p className="login-kicker">{copy.kicker}</p>
          <h2 id="login-story-title">{copy.headline}<span>{copy.headlineAccent}</span></h2>
          <p className="login-description">{copy.description}</p>
        </div>
        <img className="login-illustration" src={illustration} alt={copy.illustration} />
        <p className="login-story-footer">{copy.tagline}</p>
      </aside>

      <section className="login-panel" aria-labelledby="login-title">
        <div className="login-content">
          <header>
            <h1 id="login-title">{copy.welcome} <span aria-hidden="true">👋</span></h1>
            <p>{copy.subtitle}</p>
          </header>

          <form className="login-form" onSubmit={event => { event.preventDefault(); void submit(); }}>
            <div className="login-field">
              <label htmlFor="login-account">{copy.account}</label>
              <div className="login-input">
                <UserOutlined aria-hidden="true" />
                <input
                  id="login-account"
                  autoComplete="username"
                  placeholder={copy.accountPlaceholder}
                  value={username}
                  onChange={event => setUsername(event.target.value)}
                />
              </div>
            </div>
            <div className="login-field">
              <label htmlFor="login-password">{copy.password}</label>
              <div className="login-input">
                <LockOutlined aria-hidden="true" />
                <input
                  id="login-password"
                  type={passwordVisible ? 'text' : 'password'}
                  autoComplete="current-password"
                  placeholder={copy.passwordPlaceholder}
                  value={password}
                  onChange={event => setPassword(event.target.value)}
                />
                <button type="button" aria-label={passwordVisible ? copy.hidePassword : copy.showPassword} onClick={() => setPasswordVisible(visible => !visible)}>
                  {passwordVisible ? <EyeInvisibleOutlined /> : <EyeOutlined />}
                </button>
              </div>
            </div>
            <div className="login-options">
              <label>
                <input type="checkbox" checked={remember} onChange={event => setRemember(event.target.checked)} />
                {copy.remember}
              </label>
            </div>
            {error && <p className="login-error" role="alert">{error}</p>}
            <button className="login-submit" type="submit" disabled={submitting || !username.trim() || !password}>
              {submitting ? copy.submitting : copy.submit}<ArrowRightOutlined />
            </button>
          </form>
          <p className="login-help">{copy.help}</p>
        </div>
        <footer className="login-copyright">{copy.copyright}</footer>
      </section>
    </main>
  );
}
