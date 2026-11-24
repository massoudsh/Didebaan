"""
Competitor-informed operational insights.

Five capabilities that appear across Iranian and international fraud/AML platforms
(Dademan, SAS Fraud Management, NICE Actimize, Unit21):
  - explainable customer risk rating (CDD/EDD factor breakdown)
  - entity network analysis with risk-ranked peers
  - deterministic investigation summary assembled from recorded facts
  - rule effectiveness and tuning signals from real alert outcomes
  - risk-weighted alert prioritization for triage

Everything here is computed from stored records. Nothing is an automated
decision, an official regulatory filing, or a trained production model.
"""
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Alert, Customer, Rule, Transaction
from .permissions import RolePermission
from .services.alert_generator import get_alert_generator

SEVERITY_SCORE = {'LOW': 10, 'MEDIUM': 30, 'HIGH': 60, 'CRITICAL': 100}
RISK_LEVEL_SCORE = {'LOW': 0, 'MEDIUM': 33, 'HIGH': 66, 'CRITICAL': 100}
OPEN_STATUSES = ('OPEN', 'UNDER_REVIEW', 'ESCALATED')


def _bounded_int(value, default, low, high, name):
    """Validate integer query params; reject out-of-range values instead of silently clamping."""
    if value is None or value == '':
        return default
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise serializers.ValidationError({name: f'Must be an integer between {low} and {high}.'})
    if isinstance(value, bool) or not low <= number <= high:
        raise serializers.ValidationError({name: f'Must be an integer between {low} and {high}.'})
    return number


def risk_level_for(score):
    if score >= 75:
        return 'CRITICAL'
    if score >= 50:
        return 'HIGH'
    if score >= 25:
        return 'MEDIUM'
    return 'LOW'


def high_risk_countries():
    """Countries marked high-risk by active GEOGRAPHIC rules, not a hardcoded list."""
    codes = set()
    for configuration in Rule.objects.filter(status='ACTIVE', rule_type='GEOGRAPHIC').values_list('configuration', flat=True):
        if isinstance(configuration, dict):
            codes.update(c for c in configuration.get('high_risk_countries', []) if isinstance(c, str))
    return codes


def _factor(key, label, score, weight, detail):
    score = round(max(0.0, min(100.0, float(score))), 1)
    return {
        'key': key,
        'label': label,
        'score': score,
        'weight': round(weight, 2),
        'contribution': round(score * weight, 2),
        'detail': detail,
    }


def build_risk_rating(customer, now=None):
    """Weighted, explainable customer risk rating. Weights sum to 1.0."""
    now = now or timezone.now()
    window = now - timedelta(days=90)

    kyc_fields = [customer.national_id, customer.address, customer.city, customer.phone, customer.date_of_birth, customer.email]
    filled = sum(1 for value in kyc_fields if value)
    kyc_pct = round(filled / len(kyc_fields) * 100)
    kyc = _factor('kyc', 'کامل‌بودن اطلاعات هویتی (KYC)', kyc_pct, 0.15,
                  f'{filled} از {len(kyc_fields)} فیلد کلیدی تکمیل شده است.')

    pep = _factor('pep', 'شخص در معرض خطر سیاسی (PEP)', 100 if customer.is_pep else 0, 0.20,
                  'مشتری با علامت PEP ثبت شده است.' if customer.is_pep else 'علامت PEP ثبت نشده است.')

    age_days = max(0, (now - customer.registration_date).days)
    age_score = 100 if age_days < 30 else 75 if age_days < 90 else 50 if age_days < 180 else 30 if age_days < 365 else 10
    age = _factor('account_age', 'عمر حساب', age_score, 0.10, f'{age_days} روز از ثبت مشتری گذشته است.')

    recent = Transaction.objects.filter(customer=customer, status='COMPLETED', transaction_date__gte=window)
    txn_count = recent.count()
    count_score = 100 if txn_count > 50 else 75 if txn_count > 20 else 50 if txn_count > 10 else 30 if txn_count > 3 else 10
    volume = _factor('transaction_volume', 'حجم تراکنش ۹۰ روز', count_score, 0.15,
                     f'{txn_count} تراکنش تکمیل‌شده در ۹۰ روز اخیر.')

    high_value = recent.filter(amount__gte=Decimal('100000000')).count()
    value_score = 100 if high_value > 5 else 70 if high_value > 2 else 40 if high_value > 0 else 0
    value = _factor('high_value', 'تراکنش‌های بزرگ', value_score, 0.15,
                    f'{high_value} تراکنش با مبلغ ۱۰۰ میلیون ریال یا بیشتر.')

    alerts = Alert.objects.filter(customer=customer)
    critical = alerts.filter(severity='CRITICAL').count()
    high = alerts.filter(severity='HIGH').count()
    total_alerts = critical + high + alerts.filter(severity__in=['LOW', 'MEDIUM']).count()
    alert_score = 100 if critical else 75 if high else 50 if total_alerts else 0
    history = _factor('alert_history', 'سابقهٔ هشدار', alert_score, 0.15,
                      f'{total_alerts} هشدار، شامل {critical} بحرانی و {high} با شدت بالا.')

    risky = high_risk_countries()
    hits = recent.exclude(receiver_country='').filter(receiver_country__in=risky).count() if risky else 0
    geo_hit = customer.country not in ('', 'IR') or hits > 0
    geo = _factor('geography', 'جغرافیای پرخطر', 100 if geo_hit else 0, 0.10,
                  'کشور مشتری یا مقصد تراکنش در فهرست قوانین جغرافیایی فعال است.' if geo_hit
                  else 'جغرافیای پرخطری ثبت نشده است.')

    factors = [kyc, pep, age, volume, value, history, geo]
    score = round(sum(f['contribution'] for f in factors), 1)
    top = max(factors, key=lambda f: f['contribution'])
    level = risk_level_for(score)
    due_diligence = 'EDD' if score >= 75 else 'CDD' if score >= 50 else 'STANDARD'

    return {
        'customer_id': customer.customer_id,
        'customer_name': f'{customer.first_name} {customer.last_name}'.strip(),
        'score': score,
        'level': level,
        'stored_risk_level': customer.current_risk_level,
        'due_diligence': due_diligence,
        'factors': factors,
        'top_factor': top['key'],
        'explanation': f'بیشترین اثر از «{top["label"]}» با سهم {top["contribution"]} از ۱۰۰ است.',
        'computed_at': now,
        'policy': 'وزن‌دهی شفاف و قابل‌تغییر؛ جایگزین سنجش رسمی ریسک یا تصمیم خودکار نیست.',
    }


class InsightsViewSet(viewsets.ViewSet):
    permission_classes = [RolePermission]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'no-store'
        return response

    @action(detail=False, methods=['get'], url_path='risk-rating')
    def risk_rating(self, request):
        customer = get_object_or_404(Customer, customer_id=request.query_params.get('customer_id', ''))
        return Response(build_risk_rating(customer))

    @action(detail=False, methods=['get'])
    def network(self, request):
        """Entity network: customer, devices, merchants, counterparties and risk-ranked peers."""
        days = _bounded_int(request.query_params.get('days'), 30, 1, 90, 'days')
        customer = get_object_or_404(Customer, customer_id=request.query_params.get('customer_id', ''))
        now = timezone.now()
        window = Q(transaction_date__gte=now - timedelta(days=days), transaction_date__lte=now)

        own = Transaction.objects.filter(window, customer=customer, status='COMPLETED').select_related('device', 'merchant')
        total = own.count()
        root = f'customer:{customer.customer_id}'
        nodes = {root: {'id': root, 'kind': 'customer', 'label': customer.customer_id,
                        'risk_level': customer.current_risk_level, 'root': True}}
        edges = {}
        device_ids, merchant_ids = set(), set()

        for txn in own.order_by('-transaction_date', 'transaction_id')[:200]:
            partners = [('device', txn.device.device_id if txn.device else ''),
                        ('merchant', txn.merchant.merchant_id if txn.merchant else ''),
                        ('counterparty', txn.receiver_account)]
            if txn.device_id:
                device_ids.add(txn.device_id)
            if txn.merchant_id:
                merchant_ids.add(txn.merchant_id)
            for kind, label in partners:
                if not label:
                    continue
                node_id = f'{kind}:{label}'
                nodes.setdefault(node_id, {'id': node_id, 'kind': kind, 'label': label, 'risk_level': '', 'root': False})
                edges[(root, node_id)] = edges.get((root, node_id), 0) + 1

        shared = Transaction.objects.filter(window, status='COMPLETED').filter(
            Q(device_id__in=device_ids) | Q(merchant_id__in=merchant_ids)
        ).exclude(customer=customer)

        peers = list(
            shared.values('customer__customer_id', 'customer__current_risk_level')
            .annotate(transactions=Count('pk'))
            .order_by('-transactions', 'customer__customer_id')[:51]
        )
        rank = {peer['customer__customer_id']: peer['transactions'] for peer in peers}
        for peer in peers[:50]:
            pid = f'customer:{peer["customer__customer_id"]}'
            nodes[pid] = {'id': pid, 'kind': 'customer', 'label': peer['customer__customer_id'],
                          'risk_level': peer['customer__current_risk_level'], 'root': False,
                          'shared_transactions': peer['transactions']}

        for txn in shared.select_related('device', 'merchant').order_by('-transaction_date')[:200]:
            peer = f'customer:{txn.customer.customer_id}'
            for kind, label, allowed in (
                ('device', txn.device.device_id if txn.device_id else '', device_ids),
                ('merchant', txn.merchant.merchant_id if txn.merchant_id else '', merchant_ids),
            ):
                if label and label in allowed:
                    key = (f'{kind}:{label}', peer) if rank.get(txn.customer.customer_id, 0) else (peer, f'{kind}:{label}')
                    edges[key] = edges.get(key, 0) + 1

        ranked = sorted(
            (n for n in nodes.values() if n['kind'] == 'customer' and not n['root']),
            key=lambda n: (RISK_LEVEL_SCORE.get(n['risk_level'], 0), n.get('shared_transactions', 0)),
            reverse=True,
        )
        return Response({
            'customer_id': customer.customer_id,
            'nodes': list(nodes.values()),
            'edges': [{'source': s, 'target': t, 'transactions': c} for (s, t), c in edges.items()],
            'peers': ranked,
            'cluster_risk': max((RISK_LEVEL_SCORE.get(n['risk_level'], 0) for n in ranked), default=0) >= 66,
            'eligible_count': total,
            'sampled_count': min(total, 200),
            'truncated': total > 200 or len(peers) > 50,
            'note': 'زیرساخت مشترک سرنخ تحقیقاتی است، نه اثبات تقلب.',
        })

    @action(detail=False, methods=['get'], url_path='rule-effectiveness')
    def rule_effectiveness(self, request):
        """Outcome-based rule signals: alert volume, false-positive rate, review pressure."""
        days = _bounded_int(request.query_params.get('days'), 90, 1, 365, 'days')
        since = timezone.now() - timedelta(days=days)
        rules = Rule.objects.order_by('name')[:200]
        results = []
        for rule in rules:
            alerts = Alert.objects.filter(triggered_rules=rule, created_at__gte=since)
            counts = alerts.aggregate(
                total=Count('pk'),
                resolved=Count('pk', filter=Q(status='RESOLVED')),
                false_positive=Count('pk', filter=Q(status='FALSE_POSITIVE')),
                open=Count('pk', filter=Q(status__in=OPEN_STATUSES)),
                critical=Count('pk', filter=Q(severity='CRITICAL')),
            )
            reviewed = counts['resolved'] + counts['false_positive']
            fp_rate = round(counts['false_positive'] / reviewed * 100, 1) if reviewed else None
            monthly = round(counts['total'] / max(days / 30, 1), 1)
            signal, reason = 'insufficient_data', 'برای تحلیل به دادهٔ بیشتری نیاز است.'
            if counts['total'] == 0:
                signal, reason = 'no_alerts', 'در این بازه هشداری از این قانون ثبت نشده است.'
            elif reviewed < 5:
                signal, reason = 'insufficient_data', f'فقط {reviewed} تصمیم نهایی ثبت شده است.'
            elif fp_rate >= 50 and monthly >= 20:
                signal, reason = 'review_threshold', 'نرخ مثبت کاذب بالا با حجم هشدار زیاد؛ بازبینی آستانه پیشنهاد می‌شود.'
            elif fp_rate <= 20 and monthly >= 5:
                signal, reason = 'effective', 'نرخ مثبت کاذب پایین با حجم معنادار هشدار.'
            else:
                signal, reason = 'monitor', 'وضعیت پایدار؛ ادامهٔ پایش کافی است.'
            results.append({
                'rule_id': str(rule.pk), 'name': rule.name, 'rule_type': rule.rule_type, 'status': rule.status,
                'version': rule.version_number,
                'alerts': counts['total'], 'open': counts['open'], 'critical': counts['critical'],
                'resolved': counts['resolved'], 'false_positive': counts['false_positive'],
                'false_positive_rate': fp_rate, 'alerts_per_month': monthly,
                'signal': signal, 'reason': reason,
            })
        results.sort(key=lambda r: (-r['alerts'], r['name']))
        return Response({'days': days, 'rules': results,
                         'notice': 'پیشنهادها فقط از تصمیم‌های ثبت‌شده محاسبه می‌شوند؛ هیچ قانونی خودکار تغییر نمی‌کند.'})

    @action(detail=False, methods=['get'])
    def prioritize(self, request):
        """Rank open cases by severity, risk, aging against SLA and entity risk."""
        limit = _bounded_int(request.query_params.get('limit'), 25, 1, 100, 'limit')
        now = timezone.now()
        sla_hours = float(get_alert_generator().get_sla_hours())
        alerts = list(Alert.objects.filter(status__in=OPEN_STATUSES)
                      .select_related('customer').order_by('created_at')[:200])
        rows = []
        for alert in alerts:
            age_hours = max(0.0, (now - alert.created_at).total_seconds() / 3600)
            aging = min(100.0, age_hours / sla_hours * 100) if sla_hours else 0.0
            severity = SEVERITY_SCORE.get(alert.severity, 30)
            risk = float(alert.risk_score or 0)
            entity = RISK_LEVEL_SCORE.get(alert.customer.current_risk_level if alert.customer_id else '', 0)
            parts = {
                'severity': round(severity * 0.4, 1),
                'risk': round(risk * 0.25, 1),
                'aging': round(aging * 0.25, 1),
                'entity': round(entity * 0.10, 1),
            }
            priority = round(sum(parts.values()), 1)
            rows.append({
                'alert_id': alert.alert_id, 'title': alert.title, 'severity': alert.severity,
                'status': alert.status, 'assigned_to': alert.assigned_to,
                'customer_id': alert.customer.customer_id if alert.customer_id else '',
                'priority': priority,
                'sla_breached': age_hours > sla_hours,
                'breakdown': parts,
            })
        rows.sort(key=lambda r: (-r['priority'], r['alert_id']))
        return Response({'as_of': now, 'sla_hours': sla_hours,
                         'evaluated': len(alerts), 'truncated': len(alerts) >= 200,
                         'results': rows[:limit],
                         'weights': {'severity': 0.4, 'risk': 0.25, 'aging': 0.25, 'entity': 0.1},
                         'notice': 'این ترتیب پیشنهادی برای تریاژ است و تصمیم نهایی با بررسی‌کننده است.'})


def build_narrative(alert):
    """Deterministic summary assembled only from facts stored on the case."""
    lines = [
        f'پروندهٔ {alert.alert_id} با عنوان «{alert.title}» و شدت {alert.severity} در وضعیت {alert.status} است.',
    ]
    if alert.customer_id:
        customer = alert.customer
        lines.append(f'مشتری مرتبط {customer.first_name} {customer.last_name} ({customer.customer_id}) با سطح ریسک '
                     f'{customer.current_risk_level} و امتیاز {customer.risk_score} است.')
    txn = alert.transaction
    if txn:
        lines.append(f'تراکنش {txn.transaction_id} از نوع {txn.transaction_type} به مبلغ {txn.amount} {txn.currency} '
                     f'با وضعیت {txn.status} ثبت شده است.')
        if txn.receiver_account:
            lines.append(f'مقصد تراکنش حساب {txn.receiver_account} است.')
        if txn.flagged_reasons:
            lines.append('سرنخ‌های ثبت‌شدهٔ تراکنش: ' + '؛ '.join(str(item) for item in txn.flagged_reasons) + '.')
    rules = list(alert.triggered_rules.values_list('name', flat=True))
    if rules:
        lines.append('قوانین فعال‌شده: ' + '، '.join(rules) + '.')
    if alert.explanation:
        reasons = [item.get('reason') or item.get('rule_name') for item in alert.explanation
                   if isinstance(item, dict) and (item.get('reason') or item.get('rule_name'))]
        if reasons:
            lines.append('دلایل هشدار: ' + '؛ '.join(reasons[:6]) + '.')
    if alert.assigned_to:
        lines.append(f'این پرونده به {alert.assigned_to} ارجاع شده است.')
    if alert.reviewed_by:
        lines.append(f'آخرین تصمیم توسط {alert.reviewed_by} ثبت شده است.')
    if alert.review_notes:
        lines.append(f'یادداشت تصمیم: {alert.review_notes}')
    comments = alert.comments.count()
    lines.append(f'{comments} یادداشت در تاریخچهٔ پرونده ثبت شده است.')
    return {
        'alert_id': alert.alert_id,
        'narrative': '\n'.join(lines),
        'fact_count': len(lines),
        'notice': 'این متن به‌طور خودکار فقط از فیلدهای ثبت‌شدهٔ پرونده ساخته شده است؛ پیش از ثبت، بازبینی انسانی لازم است.',
    }
