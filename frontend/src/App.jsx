import { useCallback, useEffect, useRef, useState } from 'react';
import { api, auth, healthStatus } from './api.js';
import Login from './components/Login.jsx';
import Dashboard from './components/Dashboard.jsx';
import AlertQueue from './components/AlertQueue.jsx';
import Intelligence from './components/Intelligence.jsx';
import EntityProfile from './components/entities/EntityProfile.jsx';
import RuleCatalog from './components/rules/RuleCatalog.jsx';
import CaseInbox from './components/cases/CaseInbox.jsx';
import ComplianceHub from './components/ComplianceHub.jsx';
import SearchBar from './components/SearchBar.jsx';
import Preview from './components/Preview.jsx';
import Icon from './components/ConsoleIcon.jsx';
import { IconButton } from './components/ui.jsx';

const TABS = [
  { id: 'dashboard', label: 'مرکز فرماندهی', icon: 'grid' },
  { id: 'alerts', label: 'صف عملیات', icon: 'bell' },
  { id: 'cases', label: 'کارتابل پرونده‌ها', icon: 'folder' },
  { id: 'intelligence', label: 'تحلیل و انطباق', icon: 'activity' },
  { id: 'compliance', label: 'انطباق و بازبینی', icon: 'shield' },
  { id: 'rules', label: 'قوانین و شفافیت', icon: 'sliders', hint: 'خواندنی برای همهٔ نقش‌ها' },
];

const ENTITY_TAB = { id: 'entity', label: 'پروفایل موجودیت', icon: 'network' };

const ROLE_LABELS = {
  AUDITOR: 'ممیز',
  INVESTIGATOR: 'بررسی‌کننده',
  SUPERVISOR: 'سرپرست',
  COMPLIANCE_OFFICER: 'افسر انطباق',
};

const ENVIRONMENT = import.meta.env?.VITE_ENVIRONMENT || (import.meta.env?.DEV ? 'development' : 'production');
const ENV_LABELS = { development: 'محیط توسعه', staging: 'محیط آزمایشی', sandbox: 'سندباکس', production: 'تولید' };

function readTheme() {
  const saved = localStorage.getItem('didebaan.theme');
  if (saved) return saved;
  return globalThis.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

export default function App() {
  const [preview, setPreview] = useState(() => globalThis.location?.hash === '#demo');
  const [theme, setTheme] = useState(readTheme);

  useEffect(() => {
    const sync = () => setPreview(globalThis.location?.hash === '#demo');
    globalThis.addEventListener('hashchange', sync);
    return () => globalThis.removeEventListener('hashchange', sync);
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem('didebaan.theme', theme);
  }, [theme]);

  const toggleTheme = () => setTheme((current) => current === 'light' ? 'dark' : 'light');
  return preview ? <Preview theme={theme} toggleTheme={toggleTheme} /> : <LiveApp theme={theme} toggleTheme={toggleTheme} />;
}

function LiveApp({ theme, toggleTheme }) {
  const [user, setUser] = useState(
    auth.token ? { username: auth.user, roles: auth.roles } : null,
  );
  const [view, setView] = useState({ tab: 'dashboard' });
  const [menuOpen, setMenuOpen] = useState(false);
  const [status, setStatus] = useState('checking');
  const [critical, setCritical] = useState(null);
  const contentRef = useRef(null);

  useEffect(() => {
    let active = true;
    const check = () => healthStatus().then((value) => active && setStatus(value));
    check();
    const timer = setInterval(check, 60000);
    const onOffline = () => setStatus('offline');
    const onOnline = () => check();
    globalThis.addEventListener?.('offline', onOffline);
    globalThis.addEventListener?.('online', onOnline);
    return () => {
      active = false;
      clearInterval(timer);
      globalThis.removeEventListener?.('offline', onOffline);
      globalThis.removeEventListener?.('online', onOnline);
    };
  }, []);

  const logout = useCallback(() => {
    auth.clear();
    setUser(null);
  }, []);

  useEffect(() => {
    auth.onUnauthorized(() => setUser(null));
  }, []);

  useEffect(() => {
    if (!user) return undefined;
    let active = true;
    api.openCount()
      .then((data) => active && setCritical(data.CRITICAL || 0))
      .catch(() => active && setCritical(null));
    return () => { active = false; };
  }, [user, view]);

  useEffect(() => {
    setMenuOpen(false);
    contentRef.current?.focus({ preventScroll: true });
  }, [view]);

  if (!user) return <Login onLogin={setUser} />;

  const tab = view.tab === 'entity' ? 'cases' : view.tab;
  const navItems = view.tab === 'entity' ? [...TABS, ENTITY_TAB] : TABS;

  function navigate(type, item) {
    if (type === 'alerts') setView({ tab: 'cases', alertId: item.alert_id });
    else if (type === 'customers') setView({ tab: 'entity', entity: { kind: 'customer', id: item.customer_id, label: item.customer_id } });
    else setView({ tab: 'entity', entity: { kind: type === 'devices' ? 'device' : 'merchant', id: item.device_id || item.merchant_id, label: item.name || item.device_id || item.merchant_id } });
  }

  const envLabel = ENV_LABELS[ENVIRONMENT] || ENVIRONMENT;

  return (
    <div className="shell">
      <a className="skip-link" href="#main-content" onClick={(event) => { event.preventDefault(); contentRef.current?.focus(); }}>پرش به محتوای اصلی</a>
      <header className="topbar">
        <IconButton label={menuOpen ? 'بستن منوی ناوبری' : 'باز کردن منوی ناوبری'} className="menu-toggle" aria-expanded={menuOpen} aria-controls="main-sidebar" onClick={() => setMenuOpen((open) => !open)}><Icon name="menu" /></IconButton>
        <div className="brand">
          <span className="brand-mark"><Icon name="shield" /></span>
          <div>
            <h1>دیده‌بان</h1>
            <p>اتاق عملیات ریسک ایران</p>
          </div>
        </div>
        <SearchBar onNavigate={navigate} />
        <div className="topbar-actions">
          <span className={`env-chip ${ENVIRONMENT === 'production' ? 'production' : ''}`} title="محیط اجرای برنامه">{envLabel}</span>
          <span className={`system-state ${status === 'offline' ? 'offline' : ''}`} role="status">
            <span className={`pulse-dot ${status === 'offline' ? 'offline' : ''}`} />
            {status === 'offline' ? 'قطع ارتباط' : status === 'online' ? 'سرویس متصل' : 'بررسی سرویس…'}
          </span>
          <button className="btn ghost" onClick={() => setView({ tab: 'alerts', filter: { severity: 'CRITICAL', status: 'OPEN' } })} aria-label={critical ? `${critical} هشدار بحرانی باز` : 'هشدارهای بحرانی'}>
            <span aria-hidden="true">⚠</span> {critical === null ? 'بحرانی' : `${critical} بحرانی`}
          </button>
          <button className="btn ghost" onClick={toggleTheme} aria-label={theme === 'light' ? 'فعال‌سازی حالت تیره' : 'فعال‌سازی حالت روشن'}>
            <Icon name={theme === 'light' ? 'moon' : 'sun'} size={18} />
          </button>
          <div className="user-menu">
            <span className="user-chip" dir="ltr">{user.username}</span>
            <small>{user.roles.map((role) => ROLE_LABELS[role] || role).join('، ') || 'مدیر سیستم'}</small>
          </div>
          <button className="btn ghost" onClick={logout}>خروج</button>
        </div>
      </header>
      <div className="workspace">
        <aside id="main-sidebar" className={`sidebar${menuOpen ? ' open' : ''}`} aria-label="ناوبری اصلی">
          <p className="eyebrow">مرکز کنترل</p>
          <nav className="side-nav">
            {navItems.map((item) => (
              <button
                key={item.id}
                className={view.tab === item.id ? 'side-link active' : 'side-link'}
                aria-current={view.tab === item.id ? 'page' : undefined}
                onClick={() => setView({ tab: item.id })}
              >
                <span className="side-icon" aria-hidden="true"><Icon name={item.icon} size={18} /></span>{item.label}
              </button>
            ))}
          </nav>
          <div className="sidebar-footer">
            <strong>فضای عملیاتی</strong>
            <small>داده‌ها و تنظیمات سامانه</small>
            <a href="#demo">نمایش دموی ساختگی <Icon name="arrow" size={15} /></a>
          </div>
        </aside>
        <main className="content" id="main-content" ref={contentRef} tabIndex={-1}>
          {tab === 'dashboard' && <Dashboard onOpenQueue={(filter) => setView({ tab: 'alerts', filter })} onOpenAlert={(alertId) => setView({ tab: 'alerts', alertId })} />}
          {tab === 'alerts' && <AlertQueue key={JSON.stringify(view)} initial={view} currentUser={user.username} roles={user.roles} onOpenEntity={(entity) => setView({ tab: 'entity', entity })} />}
          {tab === 'cases' && <CaseInbox key={JSON.stringify(view)} initial={view} currentUser={user.username} roles={user.roles} />}
          {tab === 'intelligence' && <Intelligence roles={user.roles} onOpenEntity={(entity) => setView({ tab: 'entity', entity })} />}
          {tab === 'compliance' && <ComplianceHub roles={user.roles} />}
          {tab === 'rules' && <RuleCatalog roles={user.roles} />}
          {view.tab === 'entity' && <EntityProfile entity={view.entity} roles={user.roles} onBack={() => setView({ tab: 'cases' })} onOpenAlert={(alertId) => setView({ tab: 'cases', alertId })} />}
        </main>
      </div>
    </div>
  );
}
