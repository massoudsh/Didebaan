import test, { afterEach, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import { act, create } from 'react-test-renderer';
import ComplianceHub from './ComplianceHub.jsx';
import { api } from '../api.js';

let renderer;
const originals = { ...api };
const text = (node) => node.children.map((child) => (typeof child === 'string' ? child : text(child))).join('');
const button = (label) => renderer.root.findAllByType('button').find((node) => text(node) === label);
const mount = async (roles = ['COMPLIANCE_OFFICER']) => act(async () => { renderer = create(<ComplianceHub roles={roles} />); });
const view = () => JSON.stringify(renderer.toJSON());

beforeEach(() => {
  api.reviews = async () => ({
    as_of: '2026-12-01', summary: { overdue: 1, due_soon: 0, upcoming: 1 },
    cycles: { CRITICAL: 6, HIGH: 12, MEDIUM: 24, LOW: 36 },
    results: [
      { customer_id: 'C-OLD', name: 'علی کریمی', risk_level: 'MEDIUM', cycle_months: 24, due_date: '2026-10-01', days_until_due: -61, status: 'overdue' },
      { customer_id: 'C-NEW', name: 'مریم رضایی', risk_level: 'CRITICAL', cycle_months: 6, due_date: '2027-05-01', days_until_due: 151, status: 'upcoming' },
    ],
  });
  api.typologies = async () => ({
    coverage: { covered: 1, total: 2, active_rules: 1 },
    typologies: [
      { key: 'pep', name: 'اشخاص در معرض خطر سیاسی', plain: 'دادرسی مضاعف', indicators: ['علامت PEP'], fatf: 'FATF 12', rule_type: 'PEP', covered: true },
      { key: 'structuring', name: 'تجزیهٔ تراکنش', plain: 'شکستن مبلغ', indicators: ['مبالغ زیر آستانه'], fatf: 'FATF 20', rule_type: 'PATTERN', covered: false },
    ],
  });
  api.rescreen = async () => ({
    screened_customers: 10, total_customers: 10, watchlist_entries: 3, match_count: 1, truncated: false,
    matches: [{ customer_id: 'C-1', name: 'علی', entry_name: 'علی کریمی', source_list: 'TEST', match_type: 'national_id', score: 100 }],
    notice: 'نیازمند بررسی انسانی',
  });
  api.routing = async () => ({
    candidates: [{ username: 'investigator', open_cases: 0 }],
    results: [{ alert_id: 'A-1', severity: 'CRITICAL', customer_id: 'C-1', recommended_owner: 'investigator', owner_load_before: 0 }],
    notice: 'توزیع پیشنهادی',
  });
  api.reports = async () => ({
    results: [{ report_id: 'R-1', report_type: 'SAR', status: 'DRAFT', title: 'گزارش نمونه' }],
  });
  api.reportComments = async () => [];
});

afterEach(() => {
  if (renderer) act(() => renderer.unmount());
  renderer = undefined;
  Object.assign(api, originals);
});

test('review queue shows overdue customers and lets compliance record a review', async () => {
  let completed;
  api.completeReview = async (customerId, notes) => {
    completed = { customerId, notes };
    return { customer_id: customerId, name: 'علی کریمی', due_date: '2028-12-01' };
  };
  await mount();
  assert.ok(view().includes('دیرکرد'));
  assert.ok(view().includes('C-OLD'));
  const rows = renderer.root.findAll((node) => node.type === 'button' && text(node) === 'ثبت بازبینی');
  await act(async () => rows[0].props.onClick({ stopPropagation() {} }));
  await act(async () => renderer.root.findByType('textarea').props.onChange({ target: { value: '  مدارک به‌روز شد ' } }));
  await act(async () => button('ثبت بازبینی و موعد بعدی').props.onClick());
  assert.deepEqual(completed, { customerId: 'C-OLD', notes: 'مدارک به‌روز شد' });
  assert.ok(view().includes('بازبینی ثبت شد'));
});

test('auditors see the review queue read-only', async () => {
  await mount(['AUDITOR']);
  assert.equal(button('ثبت بازبینی'), undefined);
  assert.ok(view().includes('فقط انطباق'));
});

test('typology library shows coverage and instantiates a draft rule for compliance', async () => {
  let instantiated;
  api.instantiateTypology = async (key) => {
    instantiated = key;
    return { rule: { name: 'تجزیهٔ تراکنش' } };
  };
  await mount();
  await act(async () => button('کتابخانهٔ تیپولوژی').props.onClick());
  assert.ok(view().includes('پوشش‌داده‌شده'));
  assert.ok(view().includes('بدون قانون فعال'));
  const buttons = renderer.root.findAll((node) => node.type === 'button' && text(node) === 'ساخت قانون پیش‌نویس');
  await act(async () => buttons[1].props.onClick());
  assert.equal(instantiated, 'structuring');
  assert.ok(view().includes('قانون پیش‌نویس'));
});

test('rescreening is restricted to compliance and renders matches', async () => {
  await mount(['AUDITOR']);
  await act(async () => button('بازغربالگری سبد مشتریان').props.onClick());
  assert.ok(view().includes('فقط برای افسر انطباق'));
  await act(async () => renderer.unmount());
  renderer = undefined;
  await mount(['COMPLIANCE_OFFICER']);
  await act(async () => button('بازغربالگری سبد مشتریان').props.onClick());
  await act(async () => button('اجرای بازغربالگری').props.onClick());
  assert.ok(view().includes('شناسهٔ ملی'));
  assert.ok(view().includes('نیازمند بررسی انسانی'));
});

test('routing requires confirmation before applying assignments', async () => {
  let applied;
  api.applyRouting = async (body) => {
    applied = body;
    return { assigned_count: 1 };
  };
  await mount(['SUPERVISOR']);
  await act(async () => button('مسیریابی هشدارها').props.onClick());
  assert.ok(view().includes('investigator'));
  assert.equal(applied, undefined);
  await act(async () => button('اعمال مسیریابی پیشنهادی').props.onClick());
  assert.ok(view().includes('ادامه می‌دهید'));
  await act(async () => button('اعمال مسیریابی').props.onClick());
  assert.deepEqual(applied, { limit: 25 });
  assert.ok(view().includes('ارجاع شد'));
});

test('report workflow approves through a confirmation and records history', async () => {
  let approved;
  api.approveReport = async (reportId, comment) => {
    approved = { reportId, comment };
    return { report_id: 'R-1', report_type: 'SAR', status: 'APPROVED', title: 'گزارش نمونه' };
  };
  api.reportComments = async () => [{ id: 1, comment_type: 'APPROVAL', author: 'compliance', comment: 'تأیید شد', created_at: '2026-12-01T10:00:00Z' }];
  await mount();
  await act(async () => button('گزارش‌های نظارتی').props.onClick());
  const report = renderer.root.findAll((node) => node.type === 'button').find((node) => text(node).includes('گزارش نمونه'));
  await act(async () => report.props.onClick());
  await act(async () => renderer.root.findByType('textarea').props.onChange({ target: { value: 'تأیید شد' } }));
  await act(async () => button('تأیید گزارش').props.onClick());
  assert.ok(view().includes('ثبت می‌شود'));
  await act(async () => button('تأیید').props.onClick());
  assert.deepEqual(approved, { reportId: 'R-1', comment: 'تأیید شد' });
  assert.ok(view().includes('APPROVAL'));
});

test('a compliance officer can generate a report draft and it opens in the workflow', async () => {
  let payload;
  api.reports = async () => ({ results: [] });
  api.generateReport = async (body) => {
    payload = body;
    return { report_id: 'R-9', report_type: 'SAR', status: 'DRAFT', title: 'گزارش تازه' };
  };
  api.reportComments = async () => [];
  await mount();
  await act(async () => button('گزارش‌های نظارتی').props.onClick());
  assert.ok(view().includes('گزارشی ثبت نشده'));
  await act(async () => button('ساخت گزارش جدید').props.onClick());
  const dateInputs = renderer.root.findAll((node) => node.type === 'input' && node.props.type === 'date');
  await act(async () => dateInputs[0].props.onChange({ target: { value: '2026-12-01' } }));
  await act(async () => dateInputs[1].props.onChange({ target: { value: '2026-12-07' } }));
  await act(async () => renderer.root.findByType('form').props.onSubmit({ preventDefault() {} }));
  assert.equal(payload.report_type, 'SAR');
  assert.equal(payload.format, 'JSON');
  assert.ok(payload.period_start.startsWith('2026-12-01'));
  assert.ok(payload.period_end.startsWith('2026-12-07'));
  assert.equal(payload.threshold, undefined);
  assert.ok(view().includes('R-9'));
  assert.ok(view().includes('پیش‌نویس'));
});
