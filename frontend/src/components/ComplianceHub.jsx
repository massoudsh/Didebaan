import { useCallback, useEffect, useState } from 'react';
import { api } from '../api.js';
import { fmtDate, fmtNumber, fmtScore } from '../format.js';
import { Button, ConfirmBar, DataTable, EmptyState, ErrorState, InlineNotice, TableSkeleton } from './ui.jsx';

const TOOLS = [
  ['reviews', 'بازبینی دوره‌ای مشتریان', 'موعد بازبینی بر اساس سطح ریسک؛ دیرکردها پیش از همه دیده می‌شوند.'],
  ['typologies', 'کتابخانهٔ تیپولوژی', 'الگوهای شناخته‌شدهٔ پول‌شویی و تقلب با قالب قانون آماده.'],
  ['rescreen', 'بازغربالگری سبد مشتریان', 'بررسی همهٔ مشتریان فعال در برابر فهرست پایش.'],
  ['routing', 'مسیریابی هشدارها', 'توزیع پرونده‌های بدون مالک بر اساس بار کاری و شدت.'],
  ['reports', 'گزارش‌های نظارتی', 'چرخهٔ تأیید و ارسال گزارش با تاریخچهٔ ممیزی.'],
];

const REVIEW_STATUS = {
  overdue: { label: 'دیرکرد', tone: 'sev-CRITICAL' },
  due_soon: { label: 'نزدیک موعد', tone: 'sev-HIGH' },
  upcoming: { label: 'در موعد', tone: 'st-RESOLVED' },
};
const RISK_LABELS = { LOW: 'کم', MEDIUM: 'متوسط', HIGH: 'بالا', CRITICAL: 'بحرانی' };
const REPORT_STATUS = { DRAFT: 'پیش‌نویس', GENERATED: 'تولیدشده', APPROVED: 'تأییدشده', SUBMITTED: 'ارسالی' };
const REPORT_TYPE = { SAR: 'گزارش فعالیت مشکوک (SAR)', CTR: 'گزارش تراکنش کلان (CTR)', CUSTOM: 'سفارشی' };

export default function ComplianceHub({ roles = [] }) {
  const compliance = roles.includes('COMPLIANCE_OFFICER');
  const management = compliance || roles.includes('SUPERVISOR');
  const [tool, setTool] = useState('reviews');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  function select(next) {
    setTool(next);
    setError('');
    setNotice('');
  }

  return (
    <section>
      <div className="page-head">
        <div>
          <h2>انطباق و بازبینی</h2>
          <p className="muted">بازبینی دوره‌ای، تیپولوژی‌ها، بازغربالگری و مسیریابی؛ همهٔ نتایج پیشنهادی‌اند و تصمیم نهایی انسانی است.</p>
        </div>
      </div>
      <div className="analysis-tools" role="group" aria-label="ابزارهای انطباق">
        {TOOLS.map(([id, title]) => (
          <button key={id} type="button" disabled={busy} className={`btn ${id === tool ? 'primary' : ''}`} aria-pressed={id === tool} onClick={() => select(id)}>{title}</button>
        ))}
      </div>
      <p className="muted">{TOOLS.find(([id]) => id === tool)[2]}</p>
      {error && <p className="error" role="alert">{error}</p>}
      {notice && <p className="notice" role="status">{notice}</p>}

      {tool === 'reviews' && <ReviewQueue compliance={compliance} setBusy={setBusy} setError={setError} setNotice={setNotice} />}
      {tool === 'typologies' && <TypologyLibrary compliance={compliance} setBusy={setBusy} setError={setError} setNotice={setNotice} />}
      {tool === 'rescreen' && <Rescreen compliance={compliance} setBusy={setBusy} setError={setError} setNotice={setNotice} />}
      {tool === 'routing' && <Routing management={management} setBusy={setBusy} setError={setError} setNotice={setNotice} />}
      {tool === 'reports' && <ReportWorkflow compliance={compliance} setBusy={setBusy} setError={setError} setNotice={setNotice} />}
    </section>
  );
}

function ReviewQueue({ compliance, setBusy, setError, setNotice }) {
  const [state, setState] = useState({ loading: true });
  const [status, setStatus] = useState('');
  const [active, setActive] = useState(null);
  const [notes, setNotes] = useState('');

  const load = useCallback(async () => {
    setState({ loading: true });
    try {
      setState({ loading: false, data: await api.reviews(status ? { status } : {}) });
    } catch (err) {
      setState({ loading: false, error: err.message });
    }
  }, [status]);

  useEffect(() => { load(); }, [load]);

  async function complete() {
    setBusy(true);
    setError('');
    try {
      const updated = await api.completeReview(active.customer_id, notes.trim());
      setNotice(`${updated.name}: بازبینی ثبت شد. موعد بعدی ${fmtDate(updated.due_date)}.`);
      setActive(null);
      setNotes('');
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (state.loading) return <TableSkeleton rows={5} columns={6} />;
  if (state.error) return <ErrorState message={state.error} onRetry={load} />;
  const { summary, results } = state.data;

  return (
    <div className="card panel">
      <div className="panel-head">
        <h3>صف بازبینی</h3>
        <div className="field">
          <label htmlFor="review-status">وضعیت</label>
          <select id="review-status" value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="">همه</option>
            <option value="overdue">دیرکرد</option>
            <option value="due_soon">نزدیک موعد</option>
            <option value="upcoming">در موعد</option>
          </select>
        </div>
      </div>
      <div className="stat-grid">
        <div className="stat warn"><span>دیرکرد</span><strong>{fmtNumber(summary.overdue)}</strong></div>
        <div className="stat"><span>نزدیک موعد</span><strong>{fmtNumber(summary.due_soon)}</strong></div>
        <div className="stat"><span>در موعد</span><strong>{fmtNumber(summary.upcoming)}</strong></div>
      </div>
      <DataTable
        columns={[
          { key: 'customer_id', header: 'مشتری', render: (row) => <span className="mono" dir="ltr">{row.customer_id}</span> },
          { key: 'name', header: 'نام', render: (row) => row.name },
          { key: 'risk_level', header: 'ریسک', render: (row) => RISK_LABELS[row.risk_level] || row.risk_level },
          { key: 'cycle_months', header: 'دوره (ماه)', render: (row) => fmtNumber(row.cycle_months) },
          { key: 'due_date', header: 'موعد', render: (row) => fmtDate(row.due_date) },
          { key: 'status', header: 'وضعیت', render: (row) => <span className={`badge ${REVIEW_STATUS[row.status].tone}`}>{REVIEW_STATUS[row.status].label}</span> },
          {
            key: 'action',
            header: 'اقدام',
            render: (row) => (compliance
              ? <Button variant="ghost" onClick={(event) => { event.stopPropagation(); setActive(row); setNotes(''); }}>ثبت بازبینی</Button>
              : <span className="muted">فقط انطباق</span>),
          },
        ]}
        rows={results}
        rowKey={(row) => row.customer_id}
        empty="مشتری فعالی برای بازبینی نیست."
        caption="صف بازبینی دوره‌ای مشتریان"
      />
      {active && (
        <div className="confirm-box" role="group" aria-label="ثبت بازبینی">
          <p>بازبینی {active.name} ({active.customer_id}) — نتیجه و تغییرات لازم را ثبت کنید.</p>
          <div className="field">
            <label htmlFor="review-notes">یادداشت بازبینی</label>
            <textarea id="review-notes" rows={3} value={notes} onChange={(event) => setNotes(event.target.value)} />
          </div>
          <ConfirmBar
            message="ثبت بازبینی، تاریخ آخرین بازبینی و موعد بعدی را به‌روزرسانی می‌کند."
            confirmLabel="ثبت بازبینی و موعد بعدی"
            busy={false}
            onConfirm={complete}
            onCancel={() => setActive(null)}
          />
        </div>
      )}
    </div>
  );
}

function TypologyLibrary({ compliance, setBusy, setError, setNotice }) {
  const [state, setState] = useState({ loading: true });

  const load = useCallback(async () => {
    setState({ loading: true });
    try {
      setState({ loading: false, data: await api.typologies() });
    } catch (err) {
      setState({ loading: false, error: err.message });
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  async function instantiate(item) {
    setBusy(true);
    setError('');
    try {
      const result = await api.instantiateTypology(item.key);
      setNotice(`قانون پیش‌نویس «${result.rule.name}» ساخته شد؛ پیش از فعال‌سازی شبیه‌سازی کنید.`);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (state.loading) return <TableSkeleton rows={4} columns={3} />;
  if (state.error) return <ErrorState message={state.error} onRetry={load} />;
  const { typologies, coverage } = state.data;

  return (
    <div className="card panel">
      <div className="panel-head">
        <h3>پوشش تیپولوژی</h3>
        <span className="muted">{fmtNumber(coverage.covered)} از {fmtNumber(coverage.total)} تیپولوژی قانون فعال دارد</span>
      </div>
      <ul className="rule-list" aria-label="فهرست تیپولوژی‌ها">
        {typologies.map((item) => (
          <li key={item.key}>
            <div className="rule-item">
              <span className="rule-item-head">
                <strong>{item.name}</strong>
                <span className={`badge ${item.covered ? 'st-RESOLVED' : 'sev-HIGH'}`}>{item.covered ? 'پوشش‌داده‌شده' : 'بدون قانون فعال'}</span>
              </span>
              <p>{item.plain}</p>
              <small className="muted">{item.fatf} · نوع {item.rule_type}</small>
              <small className="muted block">نشانه‌ها: {item.indicators.join('، ')}</small>
              {compliance && (
                <Button variant="ghost" onClick={() => instantiate(item)}>ساخت قانون پیش‌نویس</Button>
              )}
            </div>
          </li>
        ))}
      </ul>
      <p className="muted">قالب‌ها نقطهٔ شروع تنظیم‌اند؛ آستانه‌ها باید با شرایط سازمان بازبینی شوند.</p>
    </div>
  );
}

function Rescreen({ compliance, setBusy, setError, setNotice }) {
  const [minimumScore, setMinimumScore] = useState(85);
  const [result, setResult] = useState(null);

  async function run() {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      setResult(await api.rescreen({ minimum_score: minimumScore }));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (!compliance) {
    return <InlineNotice tone="warn">بازغربالگری سبد مشتریان فقط برای افسر انطباق در دسترس است.</InlineNotice>;
  }

  return (
    <div className="card panel">
      <div className="field">
        <label htmlFor="rescreen-score">حداقل شباهت نام (۷۰ تا ۱۰۰)</label>
        <input id="rescreen-score" type="number" min={70} max={100} value={minimumScore} onChange={(event) => setMinimumScore(Number(event.target.value))} />
      </div>
      <Button variant="primary" onClick={run}>اجرای بازغربالگری</Button>
      {result && (
        <>
          <p>{fmtNumber(result.screened_customers)} از {fmtNumber(result.total_customers)} مشتری فعال در برابر {fmtNumber(result.watchlist_entries)} مدخل بررسی شد؛ {fmtNumber(result.match_count)} تطبیق احتمالی.</p>
          {result.truncated && <InlineNotice tone="warn">نتایج محدود شده‌اند؛ برای پوشش کامل، بازغربالگری را در بازه‌های کوچک‌تر اجرا کنید.</InlineNotice>}
          <DataTable
            columns={[
              { key: 'customer_id', header: 'مشتری', render: (row) => <span className="mono" dir="ltr">{row.customer_id}</span> },
              { key: 'name', header: 'نام', render: (row) => row.name },
              { key: 'entry_name', header: 'مدخل فهرست', render: (row) => row.entry_name },
              { key: 'source_list', header: 'منبع', render: (row) => row.source_list || '—' },
              { key: 'match_type', header: 'نوع تطبیق', render: (row) => (row.match_type === 'national_id' ? 'شناسهٔ ملی' : 'شباهت نام') },
              { key: 'score', header: 'امتیاز', render: (row) => `${fmtScore(row.score)}٪` },
            ]}
            rows={result.matches}
            rowKey={(row) => row.customer_id}
            empty="تطبیقی با این آستانه یافت نشد."
            caption="نتیجهٔ بازغربالگری"
          />
          <p className="muted">{result.notice}</p>
        </>
      )}
    </div>
  );
}

function Routing({ management, setBusy, setError, setNotice }) {
  const [state, setState] = useState({ loading: true });
  const [confirming, setConfirming] = useState(false);

  const load = useCallback(async () => {
    setState({ loading: true });
    try {
      setState({ loading: false, data: await api.routing(25) });
    } catch (err) {
      setState({ loading: false, error: err.message });
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  async function apply() {
    setBusy(true);
    setError('');
    try {
      const result = await api.applyRouting({ limit: 25 });
      setNotice(`${fmtNumber(result.assigned_count)} پرونده ارجاع شد و در تاریخچهٔ هر پرونده ثبت شد.`);
      setConfirming(false);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (!management) {
    return <InlineNotice tone="warn">مسیریابی هشدارها برای سرپرست و افسر انطباق در دسترس است.</InlineNotice>;
  }
  if (state.loading) return <TableSkeleton rows={4} columns={4} />;
  if (state.error) return <ErrorState message={state.error} onRetry={load} />;
  const { results, candidates, notice } = state.data;

  return (
    <div className="card panel">
      <div className="panel-head">
        <h3>توزیع پیشنهادی</h3>
        <span className="muted">{fmtNumber(candidates.length)} بررسی‌کنندهٔ فعال</span>
      </div>
      <DataTable
        columns={[
          { key: 'alert_id', header: 'پرونده', render: (row) => <span className="mono" dir="ltr">{row.alert_id}</span> },
          { key: 'severity', header: 'شدت', render: (row) => RISK_LABELS[row.severity] || row.severity },
          { key: 'customer_id', header: 'مشتری', render: (row) => <span className="mono" dir="ltr">{row.customer_id || '—'}</span> },
          { key: 'recommended_owner', header: 'پیشنهاد ارجاع', render: (row) => <span dir="ltr">{row.recommended_owner}</span> },
          { key: 'owner_load_before', header: 'بار فعلی', render: (row) => fmtNumber(row.owner_load_before) },
        ]}
        rows={results}
        rowKey={(row) => row.alert_id}
        empty="پروندهٔ بدون مالکی برای مسیریابی نیست."
        caption="توزیع پیشنهادی هشدارها"
      />
      {confirming ? (
        <ConfirmBar
          message={`${fmtNumber(Math.min(results.length, 25))} پرونده به‌طور خودکار ارجاع می‌شود و در تاریخچهٔ هر پرونده ثبت می‌شود. ادامه می‌دهید؟`}
          confirmLabel="اعمال مسیریابی"
          onConfirm={apply}
          onCancel={() => setConfirming(false)}
        />
      ) : (
        <Button variant="primary" disabled={!results.length} onClick={() => setConfirming(true)}>اعمال مسیریابی پیشنهادی</Button>
      )}
      <p className="muted">{notice}</p>
    </div>
  );
}

function ReportWorkflow({ compliance, setBusy, setError, setNotice }) {
  const [state, setState] = useState({ loading: true });
  const [selected, setSelected] = useState(null);
  const [history, setHistory] = useState([]);
  const [comment, setComment] = useState('');
  const [pending, setPending] = useState('');

  const load = useCallback(async () => {
    setState({ loading: true });
    try {
      setState({ loading: false, data: await api.reports({}) });
    } catch (err) {
      setState({ loading: false, error: err.message });
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  async function open(report) {
    setSelected(report);
    setComment('');
    setPending('');
    try {
      setHistory(await api.reportComments(report.report_id));
    } catch (err) {
      setError(err.message);
    }
  }

  async function act(kind) {
    setBusy(true);
    setError('');
    try {
      let updated;
      if (kind === 'approve') updated = await api.approveReport(selected.report_id, comment.trim());
      else if (kind === 'reject') updated = await api.rejectReport(selected.report_id, comment.trim());
      else updated = await api.submitReport(selected.report_id, comment.trim());
      setSelected(updated);
      setPending('');
      setComment('');
      setNotice(kind === 'approve' ? 'گزارش تأیید شد.' : kind === 'reject' ? 'گزارش به پیش‌نویس بازگشت.' : 'گزارش ارسال شد و در تاریخچه ثبت شد.');
      setHistory(await api.reportComments(updated.report_id));
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (!compliance) {
    return <InlineNotice tone="warn">گزارش‌های نظارتی فقط برای افسر انطباق در دسترس است.</InlineNotice>;
  }
  if (state.loading) return <TableSkeleton rows={4} columns={4} />;
  if (state.error) return <ErrorState message={state.error} onRetry={load} />;
  const reports = state.data.results || [];

  return (
    <div className="card panel">
      {reports.length === 0 ? <EmptyState title="گزارشی ثبت نشده">گزارش‌های SAR/CTR از API گزارش‌ها ساخته می‌شوند.</EmptyState> : (
        <ul className="rule-list" aria-label="فهرست گزارش‌ها">
          {reports.map((report) => (
            <li key={report.report_id}>
              <button type="button" className={`rule-item${selected?.report_id === report.report_id ? ' active' : ''}`} aria-pressed={selected?.report_id === report.report_id} onClick={() => open(report)}>
                <span className="rule-item-head">
                  <strong>{report.title || report.report_id}</strong>
                  <span className={`badge ${report.status === 'APPROVED' ? 'st-RESOLVED' : report.status === 'SUBMITTED' ? 'st-ESCALATED' : 'st-UNDER_REVIEW'}`}>{REPORT_STATUS[report.status] || report.status}</span>
                </span>
                <small className="muted">{REPORT_TYPE[report.report_type] || report.report_type} · <span dir="ltr">{report.report_id}</span></small>
              </button>
            </li>
          ))}
        </ul>
      )}

      {selected && (
        <section className="block-section">
          <h3>{selected.title || selected.report_id}</h3>
          <p className="muted">{REPORT_TYPE[selected.report_type] || selected.report_type} · وضعیت {REPORT_STATUS[selected.status] || selected.status}</p>
          {['DRAFT', 'GENERATED'].includes(selected.status) && (
            <div className="field">
              <label htmlFor="report-comment">یادداشت یا دلیل</label>
              <textarea id="report-comment" rows={2} value={comment} onChange={(event) => setComment(event.target.value)} />
            </div>
          )}
          <div className="row-gap">
            {['DRAFT', 'GENERATED'].includes(selected.status) && <Button variant="primary" onClick={() => setPending('approve')}>تأیید گزارش</Button>}
            {['DRAFT', 'GENERATED', 'APPROVED'].includes(selected.status) && <Button onClick={() => setPending('reject')}>بازگشت به پیش‌نویس</Button>}
            {selected.status === 'APPROVED' && <Button variant="primary" onClick={() => setPending('submit')}>ارسال به مرجع</Button>}
          </div>
          {pending && (
            <ConfirmBar
              message={pending === 'reject' ? 'گزارش به پیش‌نویس بازمی‌گردد؛ دلیل الزامی است.' : 'این تغییر در تاریخچهٔ گزارش ثبت می‌شود. ادامه می‌دهید؟'}
              confirmLabel={pending === 'approve' ? 'تأیید' : pending === 'reject' ? 'ثبت بازگشت' : 'ارسال'}
              onConfirm={() => act(pending)}
              onCancel={() => setPending('')}
            />
          )}
          <h3>تاریخچه</h3>
          {history.length === 0 ? <p className="muted">تاریخچه‌ای ثبت نشده است.</p> : (
            <ul className="timeline">
              {history.map((item) => (
                <li key={item.id}>
                  <div className="tl-head"><span className="tl-type">{item.comment_type}</span><span dir="ltr">{item.author}</span><time>{fmtDate(item.created_at)}</time></div>
                  <p>{item.comment || 'بدون توضیح'}</p>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}
