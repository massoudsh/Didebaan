import test from 'node:test';
import assert from 'node:assert/strict';
import { act, create } from 'react-test-renderer';
import App from '../App.jsx';
import { alertTrend, RULES, sampleAlerts, thresholdImpact } from './previewData.js';
import { thresholdCards } from './rules/RuleCatalog.jsx';

const text = (node) => node.children.map((child) => typeof child === 'string' ? child : text(child)).join('');

test('demo includes threshold equality and counts only matching fixture observations', () => {
  const amount = RULES[0];
  assert.deepEqual(thresholdImpact(amount, 500), { total: 7, baseline: 6, proposed: 6 });
  assert.equal(thresholdImpact(amount, 900).proposed, 1);
  assert.equal(thresholdImpact(amount, 100).proposed, 7);
  assert.equal(sampleAlerts.find(({ id }) => id === 'SIM-111').value, amount.limit);
  assert.equal(alertTrend(sampleAlerts, 7).reduce((a, b) => a + b), sampleAlerts.length);
  assert.deepEqual(alertTrend(sampleAlerts, 3), [1, 1, 3]);
});

test('direct demo route needs no authentication or network and links alert evidence to its threshold', (t) => {
  t.mock.method(globalThis, 'fetch', () => assert.fail('demo must not call the network'));
  const globals = { location: { hash: '#demo' }, localStorage: { getItem: () => 'light', setItem: () => {} }, document: { documentElement: { dataset: {} } }, addEventListener: () => {}, removeEventListener: () => {} };
  for (const [name, value] of Object.entries(globals)) {
    const descriptor = Object.getOwnPropertyDescriptor(globalThis, name);
    Object.defineProperty(globalThis, name, { value, writable: true, configurable: true });
    t.after(() => descriptor ? Object.defineProperty(globalThis, name, descriptor) : Reflect.deleteProperty(globalThis, name));
  }
  let renderer;
  try {
    act(() => { renderer = create(<App />); });
    const button = (label) => renderer.root.findAllByType('button').find((node) => text(node).includes(label));
    const click = (label) => act(() => button(label).props.onClick());
    assert.match(text(renderer.root), /دادهٔ ساختگی/);
    click('تراکنش‌های متوالی در ده دقیقه');
    assert.match(text(renderer.root), /۱۳ تراکنش/);
    assert.match(text(renderer.root), /۸ تراکنش/);
    click('آزمایش این آستانه');
    const input = renderer.root.findByProps({ type: 'range' });
    assert.equal(input.props.value, 8);
    act(() => input.props.onChange({ target: { value: '20' } }));
    assert.match(text(renderer.root), /۳ کمتر/);
    click('بازنشانی آستانه');
    assert.equal(input.props.value, 8);
    click('هشدارها');
    act(() => renderer.root.findByType('select').props.onChange({ target: { value: 'CRITICAL' } }));
    assert.match(text(renderer.root), /۲ هشدار نمونه/);
    assert.doesNotMatch(text(renderer.root), /SIM-102/);
  } finally {
    if (renderer) act(() => renderer.unmount());
  }
});

test('live threshold cards interpret only known numeric threshold fields', () => {
  assert.deepEqual(thresholdCards({ rule_type: 'PATTERN', configuration: { amount_threshold: 100 } }), []);
  const cards = thresholdCards({ rule_type: 'THRESHOLD', configuration: { amount_threshold: '100', daily_count_threshold: 5, daily_amount_threshold: true, other_key: 'hidden' } });
  assert.deepEqual(cards.map(({ key, value, unit }) => [key, value, unit]), [['amount_threshold', '100', 'ریال'], ['daily_count_threshold', 5, 'تراکنش']]);
});
