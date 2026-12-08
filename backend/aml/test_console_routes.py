"""Tests for the routes that make the API and console usable in a browser."""
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from .models import Alert, Customer, Device, Transaction


class RelatedAlertsTest(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='reviewer')
        self.user.groups.add(Group.objects.get_or_create(name='INVESTIGATOR')[0])
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.customer = Customer.objects.create(customer_id='C-1', first_name='علی', last_name='کریمی', email='c1@example.invalid')
        self.other = Customer.objects.create(customer_id='C-2', first_name='مریم', last_name='رضایی', email='c2@example.invalid')
        self.first = self.make_alert('A-1', self.customer)
        self.second = self.make_alert('A-2', self.customer)
        self.make_alert('A-3', self.other)

    def make_alert(self, alert_id, customer):
        txn = Transaction.objects.create(
            transaction_id=f'T-{alert_id}', customer=customer, transaction_type='TRANSFER',
            amount=1000, status='COMPLETED', device=Device.objects.get_or_create(device_id='DEV-1')[0],
        )
        return Alert.objects.create(alert_id=alert_id, transaction=txn, customer=customer,
                                    title=alert_id, severity='MEDIUM', risk_score=40)

    def test_related_lists_other_alerts_for_the_same_customer(self):
        response = self.client.get(f'/api/alerts/{self.first.alert_id}/related/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual([row['alert_id'] for row in response.data['results']], ['A-2'])

    def test_related_is_empty_for_a_customer_with_one_alert(self):
        response = self.client.get('/api/alerts/A-3/related/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {'count': 0, 'results': []})

    def test_related_requires_an_operational_role(self):
        self.client.force_authenticate(get_user_model().objects.create_user(username='outsider'))
        self.assertEqual(self.client.get('/api/alerts/A-1/related/').status_code, 403)


class BrowserEntryPointsTest(TestCase):
    def test_browsable_api_offers_a_session_login(self):
        self.assertEqual(reverse('rest_framework:login'), '/api-auth/login/')
        response = self.client.get('/api/transactions/', HTTP_ACCEPT='text/html')
        self.assertContains(response, 'Log in', status_code=403)
        login = self.client.get('/api-auth/login/?next=/api/transactions/')
        self.assertEqual(login.status_code, 200)

    def test_browser_403_explains_how_to_sign_in_in_persian(self):
        response = self.client.get('/api/transactions/', HTTP_ACCEPT='text/html')
        self.assertEqual(response.status_code, 403)
        self.assertIn('api-auth/login', response.data['detail'])

    def test_json_clients_keep_the_machine_readable_error(self):
        response = self.client.get('/api/transactions/', HTTP_ACCEPT='application/json')
        self.assertEqual(response.status_code, 403)
        self.assertNotIn('api-auth/login', str(response.data['detail']))

    def test_demo_redirects_to_the_console_demo(self):
        response = self.client.get('/demo/')
        self.assertRedirects(response, '/console/#demo', fetch_redirect_response=False)

    def test_console_explains_how_to_build_when_the_bundle_is_missing(self):
        with override_settings(CONSOLE_DIST='/nonexistent/console/dist'):
            response = self.client.get('/console/')
        self.assertEqual(response.status_code, 503)
        self.assertContains(response, 'npm --prefix frontend run build', status_code=503)

    def test_console_serves_index_assets_and_spa_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'assets').mkdir()
            (root / 'index.html').write_text('<!doctype html><title>console</title>', encoding='utf-8')
            (root / 'assets' / 'app.js').write_text('console.log(1)', encoding='utf-8')
            with override_settings(CONSOLE_DIST=str(root)):
                index = self.client.get('/console/')
                asset = self.client.get('/console/assets/app.js')
                fallback = self.client.get('/console/alerts/123')
                traversal = self.client.get('/console/../index.html')
        self.assertEqual(index.status_code, 200)
        self.assertIn('text/html', index['Content-Type'])
        self.assertEqual(asset.status_code, 200)
        self.assertIn('javascript', asset['Content-Type'])
        self.assertEqual(fallback.status_code, 200)
        self.assertIn(b'console', b''.join(fallback.streaming_content))
        self.assertNotEqual(traversal.status_code, 200)


class SeedDemoUsersTest(TestCase):
    def test_demo_accounts_cover_every_role_and_share_the_documented_password(self):
        from aml.management.commands.seed_demo import DEMO_PASSWORD, DEMO_USERS, ensure_demo_users

        created = ensure_demo_users()
        self.assertEqual(sorted(created), sorted(DEMO_USERS))
        for username, role in DEMO_USERS.items():
            user = get_user_model().objects.get(username=username)
            self.assertTrue(user.check_password(DEMO_PASSWORD))
            self.assertTrue(user.groups.filter(name=role).exists())
