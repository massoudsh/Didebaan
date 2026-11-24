"""Tests for the competitor-informed insights endpoints."""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Alert, AlertComment, Customer, Device, Rule, Transaction


class InsightsTest(TestCase):
    def setUp(self):
        self.now = timezone.now()
        self.user = get_user_model().objects.create_user(username='auditor')
        self.user.groups.add(Group.objects.get_or_create(name='AUDITOR')[0])
        self.client = APIClient()
        self.client.force_authenticate(self.user)

        self.rule = Rule.objects.create(name='Large amount', description='Threshold', rule_type='THRESHOLD',
                                        configuration={'amount_threshold': 1000}, status='ACTIVE')
        self.device = Device.objects.create(device_id='DEV-1')
        self.customer = Customer.objects.create(
            customer_id='C-1', first_name='علی', last_name='کریمی', email='c1@example.com',
            national_id='0012345678', current_risk_level='HIGH', risk_score=70, is_pep=True,
        )
        self.peer = Customer.objects.create(customer_id='C-2', first_name='مریم', last_name='رضایی',
                                            email='c2@example.com', current_risk_level='CRITICAL')
        self.txn = self.make_transaction('T-1', self.customer, 200000000)
        self.make_transaction('T-2', self.peer, 500)
        self.alert = Alert.objects.create(alert_id='A-1', transaction=self.txn, customer=self.customer,
                                          title='Large transfer', description='Above threshold', severity='HIGH',
                                          risk_score=80, assigned_to='auditor')
        self.alert.triggered_rules.add(self.rule)

    def make_transaction(self, transaction_id, customer, amount):
        return Transaction.objects.create(
            transaction_id=transaction_id, customer=customer, transaction_type='TRANSFER',
            amount=Decimal(amount), status='COMPLETED', device=self.device, receiver_account='ACC-1',
            transaction_date=self.now - timedelta(hours=2),
        )

    def test_risk_rating_is_explainable_weighted_and_read_only(self):
        before = (self.customer.current_risk_level, self.customer.risk_score)
        response = self.client.get('/api/insights/risk-rating/', {'customer_id': 'C-1'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Cache-Control'], 'no-store')
        data = response.data
        self.assertEqual(len(data['factors']), 7)
        self.assertAlmostEqual(sum(f['weight'] for f in data['factors']), 1.0, places=2)
        self.assertAlmostEqual(data['score'], round(sum(f['contribution'] for f in data['factors']), 1), places=1)
        self.assertEqual(data['level'], data['level'].upper())
        self.assertIn(data['due_diligence'], {'STANDARD', 'CDD', 'EDD'})
        pep = next(f for f in data['factors'] if f['key'] == 'pep')
        self.assertEqual(pep['score'], 100)
        self.customer.refresh_from_db()
        self.assertEqual(before, (self.customer.current_risk_level, self.customer.risk_score))

    def test_risk_rating_validates_customer_and_permissions(self):
        self.assertEqual(self.client.get('/api/insights/risk-rating/', {'customer_id': 'missing'}).status_code, 404)
        outsider = get_user_model().objects.create_user(username='outsider')
        client = APIClient()
        client.force_authenticate(outsider)
        self.assertEqual(client.get('/api/insights/risk-rating/', {'customer_id': 'C-1'}).status_code, 403)

    def test_network_ranks_peers_by_risk_and_marks_truncation(self):
        response = self.client.get('/api/insights/network/', {'customer_id': 'C-1', 'days': 30})
        self.assertEqual(response.status_code, 200)
        peers = response.data['peers']
        self.assertEqual([p['label'] for p in peers], ['C-2'])
        self.assertTrue(response.data['cluster_risk'])
        self.assertEqual(response.data['eligible_count'], 1)
        kinds = {n['kind'] for n in response.data['nodes']}
        self.assertTrue({'customer', 'device', 'counterparty'} <= kinds)
        self.assertTrue(any(e['transactions'] >= 1 for e in response.data['edges']))
        self.assertEqual(self.client.get('/api/insights/network/', {'customer_id': 'C-1', 'days': 0}).status_code, 400)

    def test_rule_effectiveness_uses_recorded_outcomes_only(self):
        for index, status_value in enumerate(['FALSE_POSITIVE', 'FALSE_POSITIVE', 'FALSE_POSITIVE', 'RESOLVED', 'FALSE_POSITIVE']):
            alert = Alert.objects.create(alert_id=f'FP-{index}', transaction=self.txn, customer=self.customer,
                                         title='T', description='D', severity='LOW', risk_score=30, status=status_value)
            alert.triggered_rules.add(self.rule)
        AlertComment.objects.create(alert=self.alert, comment='note', author='auditor')
        response = self.client.get('/api/insights/rule-effectiveness/', {'days': 90})
        self.assertEqual(response.status_code, 200)
        row = next(r for r in response.data['rules'] if r['rule_id'] == str(self.rule.pk))
        self.assertEqual(row['alerts'], 6)
        self.assertEqual(row['false_positive'], 4)
        self.assertEqual(row['resolved'], 1)
        self.assertEqual(row['false_positive_rate'], 80.0)
        self.assertIn(row['signal'], {'review_threshold', 'monitor'})
        self.rule.refresh_from_db()
        self.assertEqual(self.rule.status, 'ACTIVE')

    def test_prioritize_orders_by_weighted_score_and_reports_breakdown(self):
        old = Alert.objects.create(alert_id='A-OLD', transaction=self.txn, customer=self.customer,
                                   title='Old critical', description='D', severity='CRITICAL', risk_score=95)
        Alert.objects.filter(pk=old.pk).update(created_at=self.now - timedelta(hours=100))
        old.refresh_from_db()
        old.triggered_rules.add(self.rule)
        response = self.client.get('/api/insights/prioritize/', {'limit': 10})
        self.assertEqual(response.status_code, 200)
        results = response.data['results']
        self.assertEqual(results[0]['alert_id'], 'A-OLD')
        self.assertTrue(results[0]['sla_breached'])
        self.assertAlmostEqual(results[0]['priority'], round(sum(results[0]['breakdown'].values()), 1), places=1)
        self.assertEqual(response.data['weights']['severity'], 0.4)
        self.assertEqual(self.client.get('/api/insights/prioritize/', {'limit': 0}).status_code, 400)

    def test_alert_summary_is_built_from_recorded_facts(self):
        self.alert.explanation = [{'rule_name': 'Large amount', 'reason': 'Above threshold'}]
        self.alert.save(update_fields=['explanation'])
        response = self.client.get('/api/alerts/A-1/summary/')
        self.assertEqual(response.status_code, 200)
        text = response.data['narrative']
        self.assertIn('A-1', text)
        self.assertIn('Large amount', text)
        self.assertIn('Above threshold', text)
        self.assertIn('T-1', text)
        self.assertEqual(response.data['fact_count'], len(text.splitlines()))
        self.assertIn('بازبینی انسانی', response.data['notice'])
