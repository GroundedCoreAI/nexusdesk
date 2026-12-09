import { useState } from 'react';
import {
  ArrowRightOutlined, CalendarOutlined, DownOutlined, EyeInvisibleOutlined,
  EyeOutlined, LockOutlined, UserOutlined,
} from '@ant-design/icons';
import copy from './zh-CN.json';
import illustration from './workspace-illustration.webp';
import './login.css';

export function LoginPage() {
  const [passwordVisible, setPasswordVisible] = useState(false);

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
        <div className="login-language">{copy.language}<DownOutlined aria-hidden="true" /></div>
        <div className="login-content">
          <header>
            <h1 id="login-title">{copy.welcome} <span aria-hidden="true">👋</span></h1>
            <p>{copy.subtitle}</p>
          </header>

          <form className="login-form" onSubmit={event => event.preventDefault()}>
            <div className="login-field">
              <label htmlFor="login-account">{copy.account}</label>
              <div className="login-input">
                <UserOutlined aria-hidden="true" />
                <input id="login-account" autoComplete="username" placeholder={copy.accountPlaceholder} />
              </div>
            </div>
            <div className="login-field">
              <label htmlFor="login-password">{copy.password}</label>
              <div className="login-input">
                <LockOutlined aria-hidden="true" />
                <input id="login-password" type={passwordVisible ? 'text' : 'password'} autoComplete="current-password" placeholder={copy.passwordPlaceholder} />
                <button type="button" aria-label={passwordVisible ? copy.hidePassword : copy.showPassword} onClick={() => setPasswordVisible(visible => !visible)}>
                  {passwordVisible ? <EyeInvisibleOutlined /> : <EyeOutlined />}
                </button>
              </div>
            </div>
            <div className="login-options">
              <label><input type="checkbox" defaultChecked />{copy.remember}</label>
              <button type="button">{copy.forgot}</button>
            </div>
            <button className="login-submit" type="submit">{copy.submit}<ArrowRightOutlined /></button>
          </form>
          <p className="login-divider">{copy.alternative}</p>
          <button className="login-sso" type="button"><CalendarOutlined />{copy.sso}</button>
          <p className="login-help">{copy.help}</p>
        </div>
        <footer className="login-copyright">{copy.copyright}</footer>
      </section>
    </main>
  );
}
