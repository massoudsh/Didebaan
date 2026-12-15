// Entirely fictional fixtures: no customer identifiers or live policy values.
export const RULES = [
  { id: 'amount', icon: 'wallet', name: 'مبلغ غیرمعمول', metric: 'مبلغ تراکنش', limit: 500, min: 100, max: 1200, step: 50, unit: 'میلیون ریال', window: 'هر تراکنش', description: 'مقایسهٔ مبلغ هر تراکنش با سقف نمونه.' },
  { id: 'velocity', icon: 'activity', name: 'تراکنش‌های پرتکرار', metric: 'تعداد تراکنش‌ها', limit: 8, min: 2, max: 20, step: 1, unit: 'تراکنش', window: '۱۰ دقیقه', description: 'شمارش تراکنش‌ها در یک پنجرهٔ ده‌دقیقه‌ای.' },
  { id: 'devices', icon: 'network', name: 'دستگاه مشترک', metric: 'تعداد حساب‌ها', limit: 3, min: 1, max: 8, step: 1, unit: 'حساب', window: '۲۴ ساعت', description: 'شمارش حساب‌های متمایز روی یک دستگاه نمونه.' },
  { id: 'merchants', icon: 'network', name: 'تنوع پذیرندگان', metric: 'تعداد پذیرندگان متمایز', limit: 6, min: 2, max: 12, step: 1, unit: 'پذیرنده', window: '۲۴ ساعت', description: 'شمارش پذیرندگان متمایز در تراکنش‌های تکمیل‌شدهٔ یک مشتری.' },
  { id: 'daily-amount', icon: 'wallet', name: 'مجموع مبلغ روزانه', metric: 'مجموع مبلغ', limit: 1500, min: 500, max: 3000, step: 100, unit: 'میلیون ریال', window: 'روز تراکنش', description: 'مقایسهٔ مجموع مبلغ تراکنش‌های تکمیل‌شدهٔ روز با حد نمونه.' },
  { id: 'daily-count', icon: 'activity', name: 'تعداد روزانهٔ تراکنش‌ها', metric: 'تعداد تراکنش‌ها', limit: 20, min: 5, max: 40, step: 1, unit: 'تراکنش', window: 'روز تراکنش', description: 'شمارش تراکنش‌های تکمیل‌شدهٔ یک مشتری در روز.' },
];

// Offsets are relative to the demo snapshot, not today's date.
export const SIGNALS = [
  ['101', 0, 'amount', 920, 'CRITICAL', 96, 'OPEN', 'انتقال با مبلغ غیرمعمول', 'انتقال بانکی'],
  ['102', 0, 'velocity', 13, 'HIGH', 83, 'UNDER_REVIEW', 'تراکنش‌های متوالی در ده دقیقه', 'درگاه اینترنتی'],
  ['103', 0, 'devices', 5, 'MEDIUM', 61, 'OPEN', 'دستگاه مشترک بین حساب‌ها', 'موبایل'],
  ['104', 1, 'amount', 680, 'HIGH', 78, 'RESOLVED', 'عبور از سقف مبلغ نمونه', 'انتقال بانکی'],
  ['105', 1, 'velocity', 7, 'MEDIUM', 53, 'OPEN', 'تراکنش‌های متوالی در ده دقیقه', 'درگاه اینترنتی'],
  ['106', 2, 'amount', 550, 'MEDIUM', 66, 'FALSE_POSITIVE', 'عبور از سقف مبلغ نمونه', 'انتقال بانکی'],
  ['107', 2, 'devices', 2, 'LOW', 39, 'OPEN', 'دستگاه مشترک بین حساب‌ها', 'موبایل'],
  ['108', 3, 'velocity', 17, 'CRITICAL', 94, 'OPEN', 'جهش تعداد تراکنش‌ها', 'درگاه اینترنتی'],
  ['109', 3, 'amount', 790, 'HIGH', 85, 'UNDER_REVIEW', 'انتقال با مبلغ غیرمعمول', 'انتقال بانکی'],
  ['110', 3, 'devices', 4, 'HIGH', 74, 'OPEN', 'دستگاه مشترک بین حساب‌ها', 'موبایل'],
  ['111', 4, 'amount', 500, 'LOW', 46, 'OPEN', 'تراکنش نزدیک به سقف نمونه', 'انتقال بانکی'],
  ['112', 4, 'velocity', 10, 'MEDIUM', 63, 'RESOLVED', 'تراکنش‌های متوالی در ده دقیقه', 'درگاه اینترنتی'],
  ['113', 5, 'amount', 620, 'HIGH', 76, 'OPEN', 'عبور از سقف مبلغ نمونه', 'انتقال بانکی'],
  ['114', 6, 'devices', 4, 'LOW', 48, 'RESOLVED', 'دستگاه مشترک بین حساب‌ها', 'موبایل'],
  ['115', 6, 'amount', 440, 'LOW', 37, 'OPEN', 'تراکنش نزدیک به سقف نمونه', 'انتقال بانکی'],
  ['116', 0, 'merchants', 9, 'HIGH', 81, 'OPEN', 'فعالیت نزد چند پذیرندهٔ متمایز', 'درگاه اینترنتی'],
  ['117', 3, 'merchants', 6, 'MEDIUM', 57, 'RESOLVED', 'عبور از حد تنوع پذیرندگان', 'موبایل'],
  ['118', 5, 'merchants', 4, 'LOW', 35, 'OPEN', 'فعالیت نزد چند پذیرندهٔ متمایز', 'درگاه اینترنتی'],
  ['119', 1, 'daily-amount', 2300, 'HIGH', 84, 'UNDER_REVIEW', 'مجموع مبلغ غیرمعمول در یک روز', 'انتقال بانکی'],
  ['120', 4, 'daily-amount', 1500, 'MEDIUM', 62, 'OPEN', 'رسیدن مجموع روزانه به آستانه', 'موبایل'],
  ['121', 5, 'daily-amount', 1400, 'LOW', 42, 'OPEN', 'مجموع مبلغ نزدیک به آستانه', 'انتقال بانکی'],
  ['122', 1, 'daily-count', 27, 'HIGH', 73, 'OPEN', 'فعالیت پرتعداد در یک روز', 'درگاه اینترنتی'],
  ['123', 4, 'daily-count', 20, 'MEDIUM', 56, 'FALSE_POSITIVE', 'رسیدن تعداد روزانه به آستانه', 'موبایل'],
  ['124', 6, 'daily-count', 18, 'LOW', 40, 'OPEN', 'تعداد روزانه نزدیک به آستانه', 'موبایل'],
].map(([id, day, ruleId, value, severity, score, status, title, channel]) => ({ id: `SIM-${id}`, day, ruleId, value, severity, score, status, title, channel }));

export const reachesThreshold = (value, limit) => value >= limit;
export const RULE_BY_ID = Object.fromEntries(RULES.map((rule) => [rule.id, rule]));
export const sampleAlerts = SIGNALS.filter(({ value, ruleId }) => reachesThreshold(value, RULE_BY_ID[ruleId].limit)).sort((a, b) => a.day - b.day || b.score - a.score);

export function thresholdImpact(rule, limit) {
  const signals = SIGNALS.filter((signal) => signal.ruleId === rule.id);
  return { total: signals.length, baseline: signals.filter(({ value }) => reachesThreshold(value, rule.limit)).length, proposed: signals.filter(({ value }) => reachesThreshold(value, limit)).length };
}

export function alertTrend(alerts, days) {
  return Array.from({ length: days }, (_, index) => alerts.filter(({ day }) => day === days - index - 1).length);
}
