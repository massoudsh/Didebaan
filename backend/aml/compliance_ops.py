"""
Compliance operations: risk-based periodic review, typology library,
portfolio rescreening and alert routing.

These mirror recurring capabilities across Iranian and international AML
platforms (Dademan, IQON, Napier Client Activity Review, FinAuth, Guardline).
Every result is advisory: no customer is blocked, no rule is activated and no
case decision is made automatically.
"""
import calendar
from datetime import date, timedelta
from difflib import SequenceMatcher

from django.contrib.auth import get_user_model
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .intelligence import normalize_text
from .models import Alert, Customer, Rule, WatchlistEntry
from .permissions import (
    MANAGEMENT_ROLES, READ_ROLES, CompliancePermission, RolePermission, user_roles,
)
from .services.alert_generator import get_alert_generator

OPEN_STATUSES = ('OPEN', 'UNDER_REVIEW', 'ESCALATED')
SEVERITY_ORDER = {'CRITICAL': 0, 'HIGH': 1, 'MEDIUM': 2, 'LOW': 3}

# Risk-based refresh cadence in months. Higher risk means more frequent review.
REVIEW_CYCLES = {'CRITICAL': 6, 'HIGH': 12, 'MEDIUM': 24, 'LOW': 36}
DUE_SOON_DAYS = 30


def add_months(value, months):
    month = value.month - 1 + months
    year = value.year + month // 12
    month = month % 12 + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def review_cycle_months(level):
    return REVIEW_CYCLES.get(level, REVIEW_CYCLES['MEDIUM'])


def review_due(customer, today=None):
    """Due date and status for a customer's periodic review."""
    today = today or timezone.localdate()
    baseline = customer.last_reviewed_at.date() if customer.last_reviewed_at else customer.registration_date.date()
    due = add_months(baseline, review_cycle_months(customer.current_risk_level))
    days = (due - today).days
    if days < 0:
        status = 'overdue'
    elif days <= DUE_SOON_DAYS:
        status = 'due_soon'
    else:
        status = 'upcoming'
    return due, status, days


def review_row(customer, today=None):
    due, status, days = review_due(customer, today)
    return {
        'customer_id': customer.customer_id,
        'name': f'{customer.first_name} {customer.last_name}'.strip(),
        'customer_type': customer.customer_type,
        'risk_level': customer.current_risk_level,
        'cycle_months': review_cycle_months(customer.current_risk_level),
        'last_reviewed_at': customer.last_reviewed_at,
        'due_date': due,
        'days_until_due': days,
        'status': status,
    }


# ── Typology library ─────────────────────────────────────────────────────────
# Templates use the configuration keys the existing rule engine already reads.
TYPOLOGIES = [
    {
        'key': 'structuring',
        'name': 'تجزیهٔ تراکنش (Structuring)',
        'fatf': 'FATF Recommendation 20 — reporting of suspicious transactions',
        'plain': 'شکستن مبالغ به بخش‌های کوچک‌تر برای عبور از آستانهٔ گزارش‌دهی.',
        'indicators': ['مبالغ کمی زیر آستانه', 'تعداد بالای تراکنش در بازهٔ کوتاه', 'حساب‌های متعدد با الگوی یکسان'],
        'rule_type': 'PATTERN',
        'risk_weight': 1.5,
        'configuration': {'structuring_threshold': 50000000, 'structuring_count': 3, 'lookback_days': 30},
    },
    {
        'key': 'rapid_movement',
        'name': 'جابه‌جایی سریع وجه (Rapid Movement)',
        'fatf': 'FATF typology — layering through rapid transfers',
        'plain': 'ورود و خروج سریع مبلغ در بازهٔ کوتاه بدون توجیه اقتصادی.',
        'indicators': ['فاصلهٔ زمانی کوتاه ورود و خروج', 'مبلغ خروج نزدیک به مبلغ ورود'],
        'rule_type': 'PATTERN',
        'risk_weight': 1.3,
        'configuration': {'rapid_transaction_threshold': 20000000, 'rapid_transaction_minutes': 30, 'rapid_transaction_count': 3},
    },
    {
        'key': 'high_value',
        'name': 'تراکنش‌های کلان',
        'fatf': 'FATF Recommendation 20 — currency transaction reporting thresholds',
        'plain': 'تراکنش بالاتر از آستانهٔ تعیین‌شده برای گزارش تراکنش کلان.',
        'indicators': ['مبلغ بالاتر از آستانهٔ سازمانی', 'تکرار مبالغ نزدیک به آستانه'],
        'rule_type': 'THRESHOLD',
        'risk_weight': 1.0,
        'configuration': {'amount_threshold': 100000000},
    },
    {
        'key': 'velocity',
        'name': 'سرعت غیرعادی تراکنش',
        'fatf': 'FATF typology — unusual transaction frequency',
        'plain': 'تعداد تراکنش در بازهٔ کوتاه بسیار بیشتر از الگوی عادی مشتری.',
        'indicators': ['تعداد بالا در ۲۴ ساعت', 'افزایش ناگهانی نسبت به میانگین'],
        'rule_type': 'VELOCITY',
        'risk_weight': 1.2,
        'configuration': {'window_hours': 24, 'count_threshold': 15},
    },
    {
        'key': 'mule_concentration',
        'name': 'تمرکز روی یک دریافت‌کننده',
        'fatf': 'FATF typology — money mule accounts',
        'plain': 'سهم بالای یک حساب مقصد از کل خروجی مشتری.',
        'indicators': ['تمرکز بیش از ۷۰٪ خروجی روی یک حساب', 'حساب مقصد تازه'],
        'rule_type': 'CONCENTRATION',
        'risk_weight': 1.2,
        'configuration': {'lookback_days': 30, 'concentration_ratio': 0.7},
    },
    {
        'key': 'pep',
        'name': 'اشخاص در معرض خطر سیاسی',
        'fatf': 'FATF Recommendation 12 — politically exposed persons',
        'plain': 'فعالیت مشتری دارای سمت سیاسی یا عمومی که نیازمند دادرسی مضاعف است.',
        'indicators': ['علامت PEP روی مشتری', 'تراکنش‌های بزرگ با طرف خارجی'],
        'rule_type': 'PEP',
        'risk_weight': 1.4,
        'configuration': {},
    },
    {
        'key': 'high_risk_geography',
        'name': 'جغرافیای پرخطر',
        'fatf': 'FATF Recommendation 19 — higher-risk countries',
        'plain': 'تراکنش با کشورهای فهرست پایش پرخطر.',
        'indicators': ['کشور مقصد در فهرست پرخطر', 'عبور از مرز بدون سابقه'],
        'rule_type': 'GEOGRAPHIC',
        'risk_weight': 1.3,
        'configuration': {'high_risk_countries': ['AF', 'SY'], 'cross_border_threshold': 1},
    },
    {
        'key': 'device_ring',
        'name': 'حلقهٔ حساب با دستگاه مشترک',
        'fatf': 'FATF typology — account farming and mule networks',
        'plain': 'یک دستگاه برای چند حساب مختلف استفاده می‌شود.',
        'indicators': ['دستگاه مشترک بین چند مشتری', 'شبیه‌ساز یا دستگاه دستکاری‌شده'],
        'rule_type': 'DEVICE_SHARING',
        'risk_weight': 1.5,
        'configuration': {'device_customer_threshold': 3, 'lookback_days': 30},
    },
    {
        'key': 'merchant_abuse',
        'name': 'سوءاستفادهٔ پذیرنده',
        'fatf': 'FATF typology — trade-based laundering and fake merchants',
        'plain': 'خرید ساختگی، بازگشت وجه غیرعادی یا نرخ شارژبک بالا.',
        'indicators': ['نرخ شارژبک بالا', 'تراکنش‌های تکراری یک پذیرنده'],
        'rule_type': 'MERCHANT_ABUSE',
        'risk_weight': 1.2,
        'configuration': {'chargeback_rate_threshold': 10, 'lookback_days': 30},
    },
    {
        'key': 'night_activity',
        'name': 'فعالیت شبانه و تعطیل',
        'fatf': 'FATF typology — unusual timing of transactions',
        'plain': 'فعالیت در ساعات غیرمتعارف که با الگوی عادی مشتری نمی‌خواند.',
        'indicators': ['تراکنش در بازهٔ شبانه', 'تکرار در روزهای تعطیل'],
        'rule_type': 'NIGHT_WEEKEND',
        'risk_weight': 0.8,
        'configuration': {'night_start_hour': 0, 'night_end_hour': 6},
    },
]


def typology_coverage():
    counts = dict(Rule.objects.filter(status='ACTIVE').values_list('rule_type').annotate(total=Count('pk')))
    total = sum(counts.values())
    return counts, total


def typology_rows():
    counts, total = typology_coverage()
    rows = []
    for item in TYPOLOGIES:
        active = counts.get(item['rule_type'], 0)
        rows.append({**item, 'active_rules': active, 'covered': active > 0})
    covered = sum(1 for row in rows if row['covered'])
    return rows, {'covered': covered, 'total': len(rows), 'active_rules': total}


def _screening_entries():
    entries = list(WatchlistEntry.objects.filter(is_active=True, entry_type='ENTITY').order_by('pk')[:5001])
    return entries


class ReviewCompleteSerializer(serializers.Serializer):
    notes = serializers.CharField(max_length=2000, allow_blank=False, trim_whitespace=True)

    def validate_notes(self, value):
        if len(value.strip()) < 3:
            raise serializers.ValidationError('Provide a short note describing the review outcome.')
        return value.strip()


class RescreenSerializer(serializers.Serializer):
    minimum_score = serializers.IntegerField(default=85, min_value=70, max_value=100)
    customer_limit = serializers.IntegerField(default=500, min_value=1, max_value=2000)
    match_limit = serializers.IntegerField(default=100, min_value=1, max_value=500)


class RoutingApplySerializer(serializers.Serializer):
    alert_ids = serializers.ListField(child=serializers.CharField(max_length=100), required=False, max_length=50)
    limit = serializers.IntegerField(default=25, min_value=1, max_value=50)


def _routing_candidates():
    User = get_user_model()
    users = User.objects.filter(is_active=True, groups__name__in=['INVESTIGATOR', 'SUPERVISOR']).distinct()
    loads = dict(
        Alert.objects.filter(status__in=OPEN_STATUSES).exclude(assigned_to='')
        .values_list('assigned_to').annotate(total=Count('pk'))
    )
    return sorted(
        ({'username': user.get_username(), 'open_cases': loads.get(user.get_username(), 0)} for user in users),
        key=lambda item: (item['open_cases'], item['username']),
    )


def routing_plan(limit=25):
    candidates = _routing_candidates()
    alerts = Alert.objects.filter(status__in=OPEN_STATUSES, assigned_to='').select_related('customer')
    ordered = sorted(alerts, key=lambda a: (SEVERITY_ORDER.get(a.severity, 9), a.created_at))[:limit]
    plan = []
    if not candidates:
        return {'candidates': [], 'results': [], 'unrouted': len(ordered),
                'notice': 'هیچ کاربر فعالی در گروه‌های بررسی‌کننده یا سرپرست وجود ندارد.'}
    loads = [item['open_cases'] for item in candidates]
    for alert in ordered:
        index = min(range(len(candidates)), key=lambda i: (loads[i], candidates[i]['username']))
        loads[index] += 1
        plan.append({
            'alert_id': alert.alert_id, 'severity': alert.severity, 'status': alert.status,
            'customer_id': alert.customer.customer_id if alert.customer_id else '',
            'recommended_owner': candidates[index]['username'],
            'owner_load_before': candidates[index]['open_cases'],
        })
    return {'candidates': candidates, 'results': plan, 'unrouted': 0,
            'notice': 'توزیع پیشنهادی بر اساس کمترین بار پروندهٔ باز است؛ اعمال آن با سرپرست یا افسر انطباق است.'}


class ComplianceOpsViewSet(viewsets.ViewSet):
    permission_classes = [RolePermission]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'no-store'
        return response

    # ── 1. Risk-based periodic review ────────────────────────────────────────
    @action(detail=False, methods=['get'])
    def reviews(self, request):
        roles = user_roles(request.user)
        if not roles & READ_ROLES:
            return Response({'detail': 'Forbidden'}, status=403)
        status_filter = request.query_params.get('status', '')
        risk_level = request.query_params.get('risk_level', '')
        try:
            limit = int(request.query_params.get('limit', 100))
        except ValueError:
            raise serializers.ValidationError({'limit': 'Must be an integer between 1 and 500.'})
        if not 1 <= limit <= 500:
            raise serializers.ValidationError({'limit': 'Must be an integer between 1 and 500.'})
        queryset = Customer.objects.filter(is_active=True)
        if risk_level:
            queryset = queryset.filter(current_risk_level=risk_level)
        total = queryset.count()
        today = timezone.localdate()
        rows = [review_row(customer, today) for customer in queryset[:500]]
        summary = {'overdue': 0, 'due_soon': 0, 'upcoming': 0}
        for row in rows:
            summary[row['status']] += 1
        if status_filter:
            rows = [row for row in rows if row['status'] == status_filter]
        rows.sort(key=lambda row: (row['days_until_due'], row['customer_id']))
        return Response({'as_of': today, 'summary': summary, 'cycles': REVIEW_CYCLES,
                         'results': rows[:limit], 'truncated': total > 500,
                         'notice': 'دورهٔ بازبینی از سطح ریسک مشتری تعیین می‌شود؛ این فهرست پیشنهادی است.'})

    @action(detail=False, methods=['post'], url_path=r'reviews/(?P<customer_id>[^/.]+)/complete',
            permission_classes=[CompliancePermission])
    def complete_review(self, request, customer_id=None):
        customer = get_object_or_404(Customer, customer_id=customer_id)
        serializer = ReviewCompleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        now = timezone.now()
        customer.last_reviewed_at = now
        customer.next_review_due = add_months(now.date(), review_cycle_months(customer.current_risk_level))
        customer.review_notes = serializer.validated_data['notes']
        customer.save(update_fields=['last_reviewed_at', 'next_review_due', 'review_notes', 'updated_at'])
        return Response({**review_row(customer), 'reviewed_by': request.user.get_username(),
                         'notice': 'بازبینی ثبت شد و در گزارش ممیزی قابل ردیابی است.'})

    # ── 2. Typology library ──────────────────────────────────────────────────
    @action(detail=False, methods=['get'])
    def typologies(self, request):
        rows, coverage = typology_rows()
        return Response({'typologies': rows, 'coverage': coverage,
                         'notice': 'پوشش بر اساس نوع قانون فعال تقریب زده می‌شود؛ قالب‌ها نقطهٔ شروع تنظیم هستند.'})

    @action(detail=False, methods=['post'], url_path=r'typologies/(?P<key>[a-z_]+)/instantiate',
            permission_classes=[CompliancePermission])
    def instantiate_typology(self, request, key=None):
        template = next((item for item in TYPOLOGIES if item['key'] == key), None)
        if not template:
            raise serializers.ValidationError({'key': 'Unknown typology.'})
        name = (request.data.get('name') or template['name']).strip()
        if Rule.objects.filter(name=name).exists():
            return Response({'detail': 'A rule with this name already exists.'}, status=409)
        configuration = request.data.get('configuration') or template['configuration']
        if not isinstance(configuration, dict):
            raise serializers.ValidationError({'configuration': 'Must be a JSON object.'})
        rule = Rule.objects.create(
            name=name, description=template['plain'], rule_type=template['rule_type'],
            configuration=configuration, status='DRAFT', risk_weight=template['risk_weight'],
            created_by=request.user.get_username(),
        )
        from .serializers import RuleSerializer
        return Response({'rule': RuleSerializer(rule).data,
                         'notice': 'قانون به‌صورت پیش‌نویس ساخته شد؛ پیش از فعال‌سازی شبیه‌سازی کنید.'},
                        status=201)

    # ── 3. Portfolio rescreening ─────────────────────────────────────────────
    @action(detail=False, methods=['post'], permission_classes=[CompliancePermission])
    def rescreen(self, request):
        serializer = RescreenSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        entries = _screening_entries()
        if len(entries) > 5000:
            raise serializers.ValidationError('Watchlist exceeds the synchronous screening limit of 5000 entities. No partial screening was performed.')
        customers = Customer.objects.filter(is_active=True).order_by('customer_id')
        total = customers.count()
        matches = []
        for customer in customers[:data['customer_limit']]:
            name = normalize_text(f'{customer.first_name} {customer.last_name}')
            national_id = normalize_text(customer.national_id)
            best = None
            for entry in entries:
                entry_name = normalize_text(entry.name)
                exact_id = bool(national_id and national_id == normalize_text(entry.national_id))
                score = round(SequenceMatcher(None, name, entry_name, autojunk=False).ratio() * 100) if name and entry_name else 0
                if exact_id or score >= data['minimum_score']:
                    candidate = {'entry_id': entry.pk, 'entry_name': entry.name, 'source_list': entry.source_list,
                                 'match_type': 'national_id' if exact_id else 'name',
                                 'score': 100 if exact_id else score}
                    if not best or candidate['score'] > best['score']:
                        best = candidate
            if best:
                matches.append({'customer_id': customer.customer_id,
                                'name': f'{customer.first_name} {customer.last_name}'.strip(),
                                'risk_level': customer.current_risk_level, **best})
        matches.sort(key=lambda row: (-row['score'], row['customer_id']))
        return Response({
            'screened_customers': min(total, data['customer_limit']),
            'total_customers': total,
            'watchlist_entries': len(entries),
            'match_count': len(matches),
            'matches': matches[:data['match_limit']],
            'truncated': total > data['customer_limit'] or len(matches) > data['match_limit'],
            'notice': 'تطبیق احتمالی نیازمند بررسی انسانی است؛ هیچ مشتری به‌طور خودکار مسدود نمی‌شود.',
        })

    # ── 4. Alert routing ─────────────────────────────────────────────────────
    @action(detail=False, methods=['get'], permission_classes=[RolePermission])
    def routing(self, request):
        if not user_roles(request.user) & MANAGEMENT_ROLES:
            return Response({'detail': 'Forbidden'}, status=403)
        try:
            limit = int(request.query_params.get('limit', 25))
        except ValueError:
            raise serializers.ValidationError({'limit': 'Must be an integer between 1 and 50.'})
        if not 1 <= limit <= 50:
            raise serializers.ValidationError({'limit': 'Must be an integer between 1 and 50.'})
        return Response(routing_plan(limit))

    @action(detail=False, methods=['post'], url_path='routing/apply',
            permission_classes=[RolePermission])
    def apply_routing(self, request):
        if not user_roles(request.user) & MANAGEMENT_ROLES:
            return Response({'detail': 'Forbidden'}, status=403)
        serializer = RoutingApplySerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        plan = routing_plan(50)
        if not plan['candidates']:
            return Response({'detail': plan['notice']}, status=400)
        wanted = set(serializer.validated_data.get('alert_ids') or [])
        limit = serializer.validated_data['limit']
        rows = [row for row in plan['results'] if not wanted or row['alert_id'] in wanted][:limit]
        generator = get_alert_generator()
        assigned_by = request.user.get_username()
        assigned = []
        for row in rows:
            alert = Alert.objects.filter(alert_id=row['alert_id']).first()
            if not alert or alert.assigned_to:
                continue
            generator.assign_alert(alert, assigned_to=row['recommended_owner'], assigned_by=assigned_by,
                                   notes='ارجاع بر اساس سیاست مسیریابی خودکار')
            assigned.append({'alert_id': row['alert_id'], 'assigned_to': row['recommended_owner']})
        return Response({'assigned': assigned, 'assigned_count': len(assigned),
                         'notice': 'ارجاع‌ها با یادداشت در تاریخچهٔ هر پرونده ثبت شدند.'})

