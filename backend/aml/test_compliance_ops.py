"""Tests for periodic review, typology library, rescreening, routing and report workflow."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .compliance_ops import add_months, review_due, review_cycle_months
from .models import Alert, AlertComment, Customer, Report, ReportComment, Rule, Transaction, WatchlistEntry


def make_user(username, role):
    user = get_user_model().objects.create_user(username=username)
    user.groups.add(Group.objects.get_or_create(name=role)[0])
    return user


class ComplianceOpsTest(TestCase):
    def setUp(self):
        cache.clear()  # DRF throttling state is process-wide; do not leak it into other tests
        self.now = timezone.now()
        self.compliance = make_user('compliance', 'COMPLIANCE_OFFICER')
        self.supervisor = make_user('supervisor', 'SUPERVISOR')
        self.investigator = make_user('investigator', 'INVESTIGATOR')
        self.auditor = make_user('auditor', 'AUDITOR')
        self.client = APIClient()
        self.client.force_authenticate(self.compliance)

        self.old = Customer.objects.create(
            customer_id='C-OLD', first_name='علی', last_name='کریمی', email='old@example.com',
            current_risk_level='MEDIUM', national_id='0012345678',
            registration_date=self.now - timedelta(days=800),
        )
        self.fresh = Customer.objects.create(
            customer_id='C-NEW', first_name='مریم', last_name='رضایی', email='new@example.com',
            current_risk_level='CRITICAL', registration_date=self.now - timedelta(days=10),
        )
        self.watch = WatchlistEntry.objects.create(
            entry_type='ENTITY', name='علی کریمی', national_id='0012345678', source_list='TEST',
        )

    def tearDown(self):
        cache.clear()

    def as_user(self, user):
        self.client.force_authenticate(user)
        return self.client

    # ── 1. Periodic review ───────────────────────────────────────────────────
    def test_review_cycle_follows_risk_level(self):
        self.assertEqual(review_cycle_months('CRITICAL'), 6)
        self.assertEqual(review_cycle_months('MEDIUM'), 24)
        due, status, days = review_due(self.old)
        self.assertEqual(status, 'overdue')
        self.assertLess(days, 0)
        _, status, _ = review_due(self.fresh)
        self.assertEqual(status, 'upcoming')
        self.assertEqual(add_months(self.now.date(), 6).month, (self.now.month + 5) % 12 + 1)

    def test_reviews_list_reports_summary_and_filters(self):
        response = self.client.get('/api/compliance/reviews/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Cache-Control'], 'no-store')
        self.assertEqual(response.data['summary']['overdue'], 1)
        rows = {row['customer_id']: row for row in response.data['results']}
        self.assertEqual(rows['C-OLD']['status'], 'overdue')
        self.assertEqual(rows['C-OLD']['cycle_months'], 24)
        self.assertEqual(rows['C-NEW']['cycle_months'], 6)
        overdue = self.client.get('/api/compliance/reviews/', {'status': 'overdue'})
        self.assertEqual([row['customer_id'] for row in overdue.data['results']], ['C-OLD'])
        self.assertEqual(self.client.get('/api/compliance/reviews/', {'limit': 0}).status_code, 400)

    def test_completing_a_review_requires_compliance_and_a_note(self):
        url = '/api/compliance/reviews/C-OLD/complete/'
        self.assertEqual(self.as_user(self.supervisor).post(url, {'notes': 'بررسی شد'}, format='json').status_code, 403)
        self.as_user(self.compliance)
        self.assertEqual(self.client.post(url, {'notes': '  '}, format='json').status_code, 400)
        response = self.client.post(url, {'notes': 'اطلاعات هویتی به‌روزرسانی شد.'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.old.refresh_from_db()
        self.assertIsNotNone(self.old.last_reviewed_at)
        self.assertEqual(self.old.next_review_due, add_months(timezone.localdate(), 24))
        self.assertIn('بازبینی ثبت شد', response.data['notice'])

    # ── 2. Typology library ──────────────────────────────────────────────────
    def test_typologies_report_coverage_from_active_rules(self):
        Rule.objects.create(name='PEP check', description='x', rule_type='PEP', configuration={}, status='ACTIVE')
        Rule.objects.create(name='Draft', description='x', rule_type='THRESHOLD', configuration={'amount_threshold': 1}, status='DRAFT')
        response = self.client.get('/api/compliance/typologies/')
        self.assertEqual(response.status_code, 200)
        rows = {row['key']: row for row in response.data['typologies']}
        self.assertTrue(rows['pep']['covered'])
        self.assertFalse(rows['high_value']['covered'])
        self.assertEqual(response.data['coverage']['active_rules'], 1)
        self.assertGreaterEqual(response.data['coverage']['total'], 5)

    def test_instantiating_a_typology_creates_a_draft_rule(self):
        url = '/api/compliance/typologies/structuring/instantiate/'
        self.assertEqual(self.as_user(self.auditor).post(url, {}, format='json').status_code, 403)
        self.as_user(self.compliance)
        response = self.client.post(url, {}, format='json')
        self.assertEqual(response.status_code, 201)
        rule = Rule.objects.get(pk=response.data['rule']['id'])
        self.assertEqual(rule.status, 'DRAFT')
        self.assertEqual(rule.rule_type, 'PATTERN')
        self.assertIn('structuring_threshold', rule.configuration)
        self.assertEqual(self.client.post(url, {}, format='json').status_code, 409)
        self.assertEqual(self.client.post('/api/compliance/typologies/unknown/instantiate/', {}, format='json').status_code, 400)

    # ── 3. Portfolio rescreening ─────────────────────────────────────────────
    def test_rescreen_matches_customers_against_active_watchlist(self):
        self.fresh.first_name, self.fresh.last_name = 'علی', 'کریمی'
        self.fresh.save()
        response = self.client.post('/api/compliance/rescreen/', {'minimum_score': 90}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['total_customers'], 2)
        matches = {row['customer_id']: row for row in response.data['matches']}
        self.assertIn('C-OLD', matches)
        self.assertEqual(matches['C-OLD']['match_type'], 'national_id')
        self.assertEqual(matches['C-OLD']['score'], 100)
        self.assertIn('C-NEW', matches)
        self.assertEqual(matches['C-NEW']['match_type'], 'name')

    def test_rescreen_is_compliance_only_and_validates_bounds(self):
        url = '/api/compliance/rescreen/'
        self.assertEqual(self.as_user(self.supervisor).post(url, {}, format='json').status_code, 403)
        self.as_user(self.compliance)
        self.assertEqual(self.client.post(url, {'minimum_score': 50}, format='json').status_code, 400)
        self.assertEqual(self.client.post(url, {'customer_limit': 5000}, format='json').status_code, 400)

    # ── 4. Alert routing ─────────────────────────────────────────────────────
    def make_alert(self, alert_id, severity='HIGH', assigned_to=''):
        txn = Transaction.objects.create(
            transaction_id=f'T-{alert_id}', customer=self.old, transaction_type='PAYMENT',
            amount=1000, status='COMPLETED', transaction_date=self.now,
        )
        return Alert.objects.create(
            alert_id=alert_id, transaction=txn, customer=self.old, title='t', description='d',
            severity=severity, risk_score=50, assigned_to=assigned_to,
        )

    def test_routing_plan_balances_load_across_candidates(self):
        self.make_alert('A-BUSY', assigned_to='investigator')
        self.make_alert('A-1', severity='CRITICAL')
        self.make_alert('A-2', severity='LOW')
        response = self.client.get('/api/compliance/routing/')
        self.assertEqual(response.status_code, 200)
        plan = response.data['results']
        self.assertEqual([row['alert_id'] for row in plan], ['A-1', 'A-2'])
        self.assertEqual(plan[0]['recommended_owner'], 'supervisor')
        self.assertEqual(plan[1]['recommended_owner'], 'investigator')

    def test_routing_apply_assigns_and_writes_case_history(self):
        self.make_alert('A-1', severity='CRITICAL')
        self.as_user(self.investigator)
        self.assertEqual(self.client.get('/api/compliance/routing/').status_code, 403)
        self.as_user(self.supervisor)
        response = self.client.post('/api/compliance/routing/apply/', {'limit': 1}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['assigned_count'], 1)
        alert = Alert.objects.get(alert_id='A-1')
        self.assertIn(alert.assigned_to, {'investigator', 'supervisor'})
        self.assertTrue(AlertComment.objects.filter(alert=alert, comment_type='ASSIGNMENT').exists())
        self.assertEqual(self.client.post('/api/compliance/routing/apply/', {'limit': 0}, format='json').status_code, 400)

    # ── 5. Report approval workflow ──────────────────────────────────────────
    def make_report(self, status_value='DRAFT'):
        return Report.objects.create(report_id='R-1', report_type='SAR', status=status_value,
                                     title='SAR test', report_data={})

    def test_report_moves_draft_approved_submitted_with_history(self):
        report = self.make_report()
        url = f'/api/reports/{report.report_id}'
        self.assertEqual(self.client.post(f'{url}/submit/', {}, format='json').status_code, 400)
        approved = self.client.post(f'{url}/approve/', {'comment': 'تأیید شد'}, format='json')
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.data['status'], 'APPROVED')
        submitted = self.client.post(f'{url}/submit/', {'regulatory_body': 'FIU'}, format='json')
        self.assertEqual(submitted.status_code, 200)
        self.assertEqual(submitted.data['status'], 'SUBMITTED')
        self.assertEqual(self.client.post(f'{url}/approve/', {}, format='json').status_code, 400)
        self.assertEqual(self.client.post(f'{url}/reject/', {'comment': 'x'}, format='json').status_code, 400)
        types = list(ReportComment.objects.filter(report=report).values_list('comment_type', flat=True))
        self.assertEqual(types, ['SUBMISSION', 'APPROVAL'])  # newest first
        history = self.client.get(f'{url}/comments/')
        self.assertEqual(len(history.data), 2)

    def test_report_rejection_requires_a_reason_and_returns_to_draft(self):
        report = self.make_report(status_value='GENERATED')
        url = f'/api/reports/{report.report_id}'
        self.assertEqual(self.client.post(f'{url}/reject/', {}, format='json').status_code, 400)
        response = self.client.post(f'{url}/reject/', {'comment': 'شواهد ناقص است.'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 'DRAFT')
        entry = ReportComment.objects.get(report=report)
        self.assertEqual((entry.comment_type, entry.previous_status, entry.new_status), ('REJECTION', 'GENERATED', 'DRAFT'))
        note = self.client.post(f'{url}/comments/', {'comment': 'یادداشت تکمیلی'}, format='json')
        self.assertEqual(note.status_code, 201)
        self.assertEqual(note.data['comment_type'], 'COMMENT')

    def test_report_workflow_is_compliance_only(self):
        report = self.make_report()
        self.as_user(self.supervisor)
        self.assertEqual(self.client.post(f'/api/reports/{report.report_id}/approve/', {}, format='json').status_code, 403)
