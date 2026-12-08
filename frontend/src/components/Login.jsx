import { useState } from 'react';
import Icon from './ConsoleIcon.jsx';
import { auth, login } from '../api.js';

// Demo accounts exist only after `manage.py seed_demo`; never advertise them in production builds.
const DEMO_HINT = (import.meta.env?.VITE_ENVIRONMENT || 'development') !== 'production';

export default function Login({ onLogin }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await login(username.trim(), password);
      onLogin({ username: auth.user, roles: auth.roles });
    } catch (err) {
      setError(err.status === 400 ? 'نام کاربری یا گذرواژه نادرست است.' : err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login-wrap">
      <div className="login-layout">
        <section className="login-intro">
          <span className="brand-mark large"><Icon name="shield" size={28} /></span>
          <p className="hero-label">دیده‌بان · اتاق عملیات ریسک</p>
          <h1>از سیگنال تا تصمیم</h1>
          <p>هشدارهای تقلب و پول‌شویی را اولویت‌بندی کنید و دلیل هر تصمیم را ثبت کنید.</p>
          <ul className="login-features">
            <li><Icon name="bell" /> صف هشدارها و شواهد هر رخداد</li>
            <li><Icon name="sliders" /> قوانین تشخیص و آزمایش آستانه‌ها</li>
            <li><Icon name="folder" /> کارتابل رسیدگی و تاریخچهٔ تصمیم‌ها</li>
          </ul>
        </section>
        <form className="login-card" onSubmit={submit}>
        <h2>ورود به فضای عملیاتی</h2>
        <p className="muted">مرکز بررسی هشدارهای تقلب و انطباق</p>
        <label>
          نام کاربری
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" required autoFocus dir="ltr" />
        </label>
        <label>
          گذرواژه
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required dir="ltr" />
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="btn primary" disabled={busy}>{busy ? 'در حال ورود…' : 'ورود'}</button>
        <div className="login-demo">
          <a className="btn" href="#demo">مشاهدهٔ دموی تعاملی <Icon name="arrow" size={17} /></a>
          <small className="muted">بدون ورود · فقط با داده‌های ساختگی</small>
          {DEMO_HINT && (
            <small className="muted" dir="ltr">
              demo accounts: demo.compliance / Demo-Pass-2026!
            </small>
          )}
        </div>
        </form>
      </div>
    </div>
  );
}
