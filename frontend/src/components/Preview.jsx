import { useLayoutEffect, useRef, useState } from 'react';
import { fmtNumber, SEVERITY_LABELS, STATUS_LABELS } from '../format.js';
import { Badge } from './ui.jsx';
import Icon from './ConsoleIcon.jsx';
import { alertTrend, RULES, RULE_BY_ID, sampleAlerts, thresholdImpact } from './previewData.js';

const NAV = [ ['overview', 'grid', 'نمای کلی'], ['alerts', 'bell', 'هشدارها'], ['thresholds', 'sliders', 'آستانه‌ها'] ];
const OPEN = ['OPEN', 'UNDER_REVIEW'];
const valueText = (value, rule) => `${fmtNumber(value)} ${rule.unit}`;

function Trend({ rows, days }) {
  const values = alertTrend(rows, days);
  const max = Math.max(4, ...values);
  const x = (index) => 30 + index * 480 / (days - 1);
  const y = (value) => 140 - 120 * value / max;
  const points = values.map((value, i) => `${x(i)},${y(value)}`).join(' ');
  return (
    <figure className="signal-chart" aria-label="تعداد هشدارهای نمونه به تفکیک روز">
      <svg viewBox="0 0 530 155" aria-hidden="true">
        <defs><linearGradient id="signal-fade" x1="0" x2="0" y1="0" y2="1" gradientUnits="objectBoundingBox"><stop stopColor="currentColor" stopOpacity=".23" /><stop offset="1" stopColor="currentColor" stopOpacity=".02" /></linearGradient></defs>
        {[0, 1, 2, 3, 4].map((line) => <line key={line} className="signal-gridline" x1="30" x2="510" y1={y(line * max / 4)} y2={y(line * max / 4)} />)}
        <polygon points={`30,140 ${points} 510,140`} fill="url(#signal-fade)" />
        <polyline points={points} fill="none" stroke="currentColor" strokeWidth="3" strokeLinejoin="round" strokeLinecap="round" />
        {values.map((value, i) => <g key={i}><circle cx={x(i)} cy={y(value)} r="4" /><text x={x(i)} y={y(value) - 9} textAnchor="middle">{fmtNumber(value)}</text></g>)}
      </svg>
      <figcaption className="signal-days" dir="ltr">{values.map((_, i) => <span key={i} dir="rtl">{i === days - 1 ? 'روز پایانی' : `${fmtNumber(days - 1 - i)} روز قبل`}</span>)}</figcaption>
      <ol className="sr-only">{values.map((value, i) => <li key={i}>{fmtNumber(days - 1 - i)} روز پیش از پایان نمونه: {fmtNumber(value)} هشدار</li>)}</ol>
    </figure>
  );
}

function AlertList({ rows, onSelect, selectedId }) {
  if (!rows.length) return <p className="empty">هشداری با این فیلتر پیدا نشد.</p>;
  return <ul className="preview-alerts">{rows.map((row) => (
    <li key={row.id}>
      <button className="preview-alert" aria-pressed={selectedId === row.id} onClick={() => onSelect(row)}>
        <span className={`metric-icon sev-${row.severity}`}><Icon name="alert" size={17} /></span>
        <span className="preview-alert-copy"><strong>{row.title}</strong><small>{RULE_BY_ID[row.ruleId].name} · {row.channel} · <bdi>{row.id}</bdi></small></span>
        <Badge kind="sev" value={row.severity} labels={SEVERITY_LABELS} />
        <Icon name="arrow" size={15} />
      </button>
    </li>
  ))}</ul>;
}

function AlertEvidence({ row, onRule }) {
  if (!row) return null;
  const rule = RULE_BY_ID[row.ruleId];
  return <section className="card panel evidence-panel" aria-labelledby="sample-evidence-title">
    <div className="panel-head"><h3 id="sample-evidence-title">چرا این هشدار فعال شد؟</h3><span className="chip" dir="ltr">{row.id}</span></div>
    <strong>{row.title}</strong>
    <p className="muted">{rule.metric} به حد نمونهٔ قانون «{rule.name}» رسید یا از آن گذشت. پنجرهٔ بررسی: {rule.window}.</p>
    <div className="evidence-values">
      <div><small>مقدار مشاهده‌شده</small><strong>{valueText(row.value, rule)}</strong></div>
      <div><small>آستانهٔ نمونه</small><strong>{valueText(rule.limit, rule)}</strong></div>
      <div><small>اختلاف با آستانه</small><strong>{valueText(row.value - rule.limit, rule)}</strong></div>
    </div>
    <div className="row-gap"><Badge kind="st" value={row.status} labels={STATUS_LABELS} /><span className="chip">امتیاز نمونه: {fmtNumber(row.score)} از ۱۰۰</span></div>
    <button className="btn" onClick={() => onRule(rule)}>آزمایش این آستانه <Icon name="arrow" size={15} /></button>
  </section>;
}

function MatchBar({ label, count, total, tone }) {
  return <div className={`match-bar ${tone}`}>
    <div><span>{label}</span><strong>{fmtNumber(count)} / {fmtNumber(total)}</strong></div>
    <progress max={total} value={count} aria-label={label} />
  </div>;
}

function Thresholds({ rule, setRule }) {
  const [limit, setLimit] = useState(rule.limit);
  const impact = thresholdImpact(rule, limit);
  const delta = impact.proposed - impact.baseline;
  return <div className="preview-grid thresholds-grid">
    <section className="card panel" aria-label="قوانین نمونه">
      <h3>قوانین نمونه</h3>
      <ul className="preview-alerts">{RULES.map((item) => <li key={item.id}><button className="preview-alert" aria-pressed={rule.id === item.id} onClick={() => setRule(item)}><span className="metric-icon"><Icon name={item.icon} size={17} /></span><span className="preview-alert-copy"><strong>{item.name}</strong><small>{valueText(item.limit, item)} · {item.window}</small></span><Icon name="arrow" size={15} /></button></li>)}</ul>
    </section>
    <section className="card panel threshold-panel">
      <div className="panel-head"><h3>{rule.name}</h3><span className="chip">{rule.window}</span></div>
      <p className="muted">{rule.description} مقادیر برابر با آستانه یا بالاتر از آن هشدار می‌دهند.</p>
      <div className="threshold-control">
        <div className="panel-head"><label htmlFor="sample-limit">آستانهٔ پیشنهادی</label><strong>{valueText(limit, rule)}</strong></div>
        <input id="sample-limit" type="range" min={rule.min} max={rule.max} step={rule.step} value={limit} aria-valuetext={valueText(limit, rule)} onChange={(event) => setLimit(Number(event.target.value))} />
        <div className="panel-head muted"><small>{valueText(rule.min, rule)}</small><small>{valueText(rule.max, rule)}</small></div>
      </div>
      <div className="evidence-values" aria-live="polite">
        <div><small>هشدار با آستانهٔ پایه</small><strong>{fmtNumber(impact.baseline)}</strong></div>
        <div><small>هشدار با آستانهٔ پیشنهادی</small><strong>{fmtNumber(impact.proposed)}</strong></div>
        <div><small>تفاوت</small><strong>{delta === 0 ? 'بدون تغییر' : `${fmtNumber(Math.abs(delta))} ${delta > 0 ? 'بیشتر' : 'کمتر'}`}</strong></div>
      </div>
      <div className="match-comparison" aria-label="سهم مشاهدات منطبق با آستانه">
        <MatchBar label="آستانهٔ پایه" count={impact.baseline} total={impact.total} tone="baseline" />
        <MatchBar label="آستانهٔ پیشنهادی" count={impact.proposed} total={impact.total} tone="proposed" />
      </div>
      <p className="muted">محاسبه روی {fmtNumber(impact.total)} مشاهدهٔ ساختگی برای این قانون؛ نتیجه به صف هشدار یا تنظیمات سامانه منتقل نمی‌شود.</p>
      <button className="btn" disabled={limit === rule.limit} onClick={() => setLimit(rule.limit)}>بازنشانی آستانه</button>
    </section>
  </div>;
}

export default function Preview({ theme, toggleTheme }) {
  const [view, setView] = useState('overview');
  const [days, setDays] = useState(7);
  const [severity, setSeverity] = useState('');
  const [alertType, setAlertType] = useState('');
  const [selection, setSelection] = useState(sampleAlerts[0].id);
  const [rule, setRule] = useState(RULES[0]);
  const mainRef = useRef(null);
  const evidenceRef = useRef(null);
  const pendingFocus = useRef(null);
  const rows = sampleAlerts.filter(({ day }) => day < days);
  const filtered = sampleAlerts.filter((row) => (!severity || row.severity === severity) && (!alertType || row.ruleId === alertType));
  const selected = filtered.find(({ id }) => id === selection) || filtered[0];

  useLayoutEffect(() => {
    if (pendingFocus.current === 'evidence') evidenceRef.current?.focus();
    if (pendingFocus.current === 'main') mainRef.current?.focus();
    pendingFocus.current = null;
  }, [view, selection, severity]);

  function navigate(next) {
    if (next !== view) pendingFocus.current = 'main';
    if (next === 'alerts') {
      setSeverity('');
      setAlertType('');
    }
    setView(next);
  }
  function selectAlert(row) {
    if (view === 'alerts' && selection === row.id) evidenceRef.current?.focus();
    else pendingFocus.current = 'evidence';
    setSelection(row.id);
    setView('alerts');
  }
  function openRule(item) {
    setRule(item);
    navigate('thresholds');
  }

  return <div className="shell preview-shell">
    <a className="skip-link" href="#preview-content" onClick={(event) => { event.preventDefault(); mainRef.current?.focus(); }}>پرش به محتوای اصلی</a>
    <header className="topbar preview-topbar">
      <div className="brand"><span className="brand-mark"><Icon name="shield" /></span><div><h1>دیده‌بان</h1><p>اتاق عملیات ریسک</p></div></div>
      <div className="topbar-actions"><span className="demo-chip">دادهٔ ساختگی</span><button className="btn ghost" aria-label={theme === 'light' ? 'فعال‌سازی حالت تیره' : 'فعال‌سازی حالت روشن'} onClick={toggleTheme}><Icon name={theme === 'light' ? 'moon' : 'sun'} size={18} /></button><a className="btn" href="#live">خروج از دمو</a></div>
    </header>
    <div className="workspace">
      <aside className="sidebar preview-sidebar">
        <p className="eyebrow">میز کار نمونه</p>
        <nav className="side-nav" aria-label="ناوبری دمو">{NAV.map(([id, icon, label]) => <button key={id} className={`side-link${view === id ? ' active' : ''}`} aria-current={view === id ? 'page' : undefined} onClick={() => navigate(id)}><Icon name={icon} size={18} />{label}</button>)}</nav>
        <div className="sidebar-footer"><strong>فضای تمرین</strong><small>بدون اتصال به داده‌های واقعی</small></div>
      </aside>
      <main className="content preview-content" id="preview-content" ref={mainRef} tabIndex={-1}>
        <div className="preview-breadcrumb">فضای تمرین <span aria-hidden="true">/</span> {NAV.find(([id]) => id === view)[2]}</div>
        {view === 'overview' ? <>
          <div className="page-head preview-heading"><div><h2>مرکز فرماندهی ریسک</h2><p className="muted">هشدارهای نمونه را بررسی کنید و اثر تغییر آستانه را ببینید.</p></div><div className="field"><label className="sr-only" htmlFor="preview-period">بازهٔ نمونه</label><select id="preview-period" value={days} onChange={(event) => setDays(Number(event.target.value))}><option value={7}>۷ روز نمونه</option><option value={3}>۳ روز نمونه</option></select></div></div>
          <div className="hero-banner preview-hero">
            <div><span className="hero-label"><Icon name="activity" size={15} /> سناریوی آموزشی</span><h2>از هشدار تا دلیل، در یک نگاه</h2><p>سیگنال را دنبال کنید، مقدار ثبت‌شده را با آستانه بسنجید و تصمیم آگاهانه‌تری بگیرید.</p><button className="btn" onClick={() => navigate('thresholds')}>آزمایش آستانه‌ها <Icon name="arrow" size={16} /></button></div>
            <svg className="hero-radar" viewBox="0 0 340 220" aria-hidden="true" fill="none"><g stroke="currentColor" opacity=".55"><circle cx="158" cy="110" r="37"/><circle cx="158" cy="110" r="70"/><circle cx="158" cy="110" r="103"/><path d="M35 110h246M158 0v220M85 37l146 146m0-146L85 183" strokeDasharray="5 5"/><path d="M158 110 259 90A103 103 0 0 0 203 17Z" fill="currentColor" opacity=".28"/></g><path d="M31 146h42l18-27 21 41 29-52 27 16 24-32h33l21-25h53" stroke="#c6b5ff" strokeWidth="2.5"/><g fill="#d9ffae"><circle cx="158" cy="110" r="5"/><circle cx="246" cy="67" r="5"/><circle cx="103" cy="73" r="4"/></g></svg>
          </div>
          <div className="preview-metrics" aria-label="شاخص‌های بازهٔ نمونه">
            {[[ 'bell', 'کل هشدارها', rows.length, 'همهٔ شدت‌ها', 'violet' ], ['alert', 'بحرانی', rows.filter((row) => row.severity === 'CRITICAL').length, 'بالاترین شدت', 'red'], ['clock', 'نیازمند رسیدگی', rows.filter((row) => OPEN.includes(row.status)).length, 'باز یا در حال بررسی', 'amber'], ['check', 'با تصمیم نهایی', rows.filter((row) => !OPEN.includes(row.status)).length, 'حل‌شده یا مثبت کاذب', 'green']].map(([icon, label, count, note, tone]) => <div className="card preview-metric" key={label}><span className={`metric-icon tone-${tone}`}><Icon name={icon} size={19} /></span><span>{label}</span><strong>{fmtNumber(count)}</strong><small>{note}</small></div>)}
          </div>
          <div className="preview-grid">
            <section className="card panel"><div className="panel-head"><div><h3>روند هشدارها</h3><small className="muted">تعداد هشدار در هر روز نمونه</small></div><span className="metric-icon"><Icon name="chart" size={18} /></span></div><Trend rows={rows} days={days} /></section>
            <section className="card panel"><div className="panel-head"><h3>آخرین هشدارها</h3><button className="btn ghost" onClick={() => navigate('alerts')}>همهٔ هشدارها <Icon name="arrow" size={15} /></button></div><AlertList rows={rows.slice(0, 3)} onSelect={selectAlert} /></section>
          </div>
        </> : view === 'alerts' ? <>
          <div className="page-head preview-heading"><div><h2>صف هشدارهای نمونه</h2><p className="muted">برای دیدن علت و دادهٔ مقایسه، یک هشدار را انتخاب کنید.</p></div></div>
          <div className="card preview-filter-bar">
            <div className="field"><label htmlFor="preview-alert-type">نوع هشدار</label><select id="preview-alert-type" value={alertType} onChange={(event) => setAlertType(event.target.value)}><option value="">همهٔ انواع</option>{RULES.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}</select></div>
            <div className="field"><label htmlFor="preview-severity">شدت هشدار</label><select id="preview-severity" value={severity} onChange={(event) => setSeverity(event.target.value)}><option value="">همهٔ شدت‌ها</option>{Object.entries(SEVERITY_LABELS).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></div>
            <button type="button" className="btn ghost" disabled={!severity && !alertType} onClick={() => { setSeverity(''); setAlertType(''); }}>پاک‌کردن فیلترها</button>
          </div>
          <div className="preview-grid"><section className="card panel"><h3 aria-live="polite">{fmtNumber(filtered.length)} هشدار نمونه</h3><AlertList rows={filtered} onSelect={selectAlert} selectedId={selected?.id} /></section><div ref={evidenceRef} tabIndex={-1} className="evidence-slot"><AlertEvidence row={selected} onRule={openRule} /></div></div>
        </> : <>
          <div className="page-head preview-heading"><div><h2>آزمایشگاه آستانه‌ها</h2><p className="muted">تغییر آستانه و شمارش هشدارهای حاصل، فقط روی دادهٔ ساختگی.</p></div></div>
          <Thresholds key={rule.id} rule={rule} setRule={setRule} />
        </>}
      </main>
    </div>
  </div>;
}
