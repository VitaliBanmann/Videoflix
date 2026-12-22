from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.test import APIClient, APIRequestFactory
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken

from .authentication import CookieJWTAuthentication

User = get_user_model()
PASSWORD = 'Very$trong-Password_9284'


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class AuthenticationApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def registration_data(self, **overrides):
        data = {
            'email': 'new.user@example.com',
            'password': PASSWORD,
            'confirmed_password': PASSWORD,
            'privacy_policy': True,
        }
        data.update(overrides)
        return data

    def make_active_user(self):
        return User.objects.create_user(
            username='active.user@example.com',
            email='active.user@example.com',
            password=PASSWORD,
            is_active=True,
            is_email_verified=True,
        )

    def login_user(self, email):
        return self.client.post(
            '/api/login/',
            {'email': email, 'password': PASSWORD},
            format='json',
        )

    def activation_token(self):
        link = mail.outbox[0].body.split('link: ')[1].strip()
        return parse_qs(urlsplit(link).query)['token'][0]

    def assert_refresh_token_rejected(self, token):
        client = APIClient()
        client.cookies['refresh_token'] = token
        response = client.post('/api/token/refresh/', {}, format='json')
        self.assertEqual(response.status_code, 401)

    def password_reset_query(self):
        link = mail.outbox[0].body.split('link: ')[1].strip()
        return parse_qs(urlsplit(link).query)

    def confirm_password_reset(self, query):
        return self.client.post(
            f"/api/password_confirm/{query['uid'][0]}/{query['token'][0]}/",
            {
                'new_password': 'New$trong-Password_4971',
                'confirm_password': 'New$trong-Password_4971',
            },
            format='json',
        )

    def test_registration_creates_inactive_user_and_sends_activation_email(self):
        response = self.client.post(
            '/api/register/', self.registration_data(), format='json'
        )
        user = User.objects.get(email='new.user@example.com')
        self.assertEqual(response.status_code, 201)
        self.assertFalse(user.is_active)
        self.assertFalse(user.is_email_verified)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertIn('pages/auth/activate.html?uid=', mail.outbox[0].body)

    def test_admin_can_open_custom_user_change_form(self):
        admin_user = User.objects.create_superuser(
            username='admin@example.com',
            email='admin@example.com',
            password=PASSWORD,
        )
        self.client.force_login(admin_user)

        response = self.client.get(
            f'/admin/accounts/customuser/{admin_user.pk}/change/'
        )

        self.assertEqual(response.status_code, 200)

    def test_registration_rejects_mismatched_password_or_missing_consent(self):
        mismatch = self.client.post(
            '/api/register/',
            self.registration_data(confirmed_password='different'),
            format='json',
        )
        no_consent = self.client.post(
            '/api/register/',
            self.registration_data(privacy_policy=False),
            format='json',
        )
        self.assertEqual(mismatch.status_code, 400)
        self.assertEqual(no_consent.status_code, 400)
        self.assertEqual(User.objects.count(), 0)

    def test_registration_duplicate_error_suggests_next_steps(self):
        self.make_active_user()
        response = self.client.post(
            '/api/register/',
            self.registration_data(email='active.user@example.com'),
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('already registered', str(response.data))
        self.assertIn('activation email', str(response.data))
        self.assertIn('sign in or reset your password', str(response.data))

    def test_missing_refresh_cookie_returns_400_and_clears_logout_cookies(self):
        refresh = self.client.post('/api/token/refresh/', {}, format='json')
        logout = self.client.post('/api/logout/', {}, format='json')
        self.assertEqual(refresh.status_code, 400)
        self.assertEqual(logout.status_code, 400)
        self.assertEqual(logout.cookies['access_token']['max-age'], 0)
        self.assertEqual(logout.cookies['refresh_token']['max-age'], 0)

    def test_activation_email_has_html_and_plain_text_with_same_link(self):
        self.client.post('/api/register/', self.registration_data(), format='json')
        message = mail.outbox[0]
        link = message.body.split('link: ')[1].strip()
        html, content_type = message.alternatives[0]
        self.assertEqual(content_type, 'text/html')
        self.assertIn(link.replace('&', '&amp;'), html)

    def test_password_reset_email_has_html_and_plain_text_with_same_link(self):
        user = self.make_active_user()
        self.client.post('/api/password_reset/', {'email': user.email}, format='json')
        message = mail.outbox[0]
        link = message.body.split('link: ')[1].strip()
        html, content_type = message.alternatives[0]
        self.assertEqual(content_type, 'text/html')
        self.assertIn(link.replace('&', '&amp;'), html)

    def test_login_response_includes_documented_user_fields(self):
        user = self.make_active_user()
        response = self.login_user(user.email)
        self.assertEqual(response.data['user']['id'], user.pk)
        self.assertEqual(response.data['user']['username'], user.username)
        self.assertIn('detail', response.data)

    def test_login_works_with_existing_admin_session(self):
        user = self.make_active_user()
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(user)
        response = self.login_user(user.email)
        self.assertEqual(response.status_code, 200)

    def test_password_reset_works_with_expired_access_cookie(self):
        user = self.make_active_user()
        self.client.cookies['access_token'] = 'expired-or-invalid'
        response = self.client.post(
            '/api/password_reset/', {'email': user.email}, format='json'
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

    def test_activation_enables_account_and_rejects_invalid_token(self):
        self.client.post('/api/register/', self.registration_data(), format='json')
        user = User.objects.get(email='new.user@example.com')
        inactive_login = self.login_user(user.email)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = self.activation_token()
        bad_response = self.client.get(f'/api/activate/{uid}/invalid/')
        response = self.client.get(f'/api/activate/{uid}/{token}/')
        user.refresh_from_db()
        self.assertEqual(inactive_login.status_code, 401)
        self.assertEqual(bad_response.status_code, 400)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(user.is_active and user.is_email_verified)
        self.assertIsNotNone(user.email_verified_at)

    def test_login_sets_http_only_cookies_and_refresh_rotates_token(self):
        self.make_active_user()
        response = self.login_user('ACTIVE.USER@EXAMPLE.COM')
        old_refresh = response.cookies['refresh_token'].value
        self.assertTrue(response.cookies['access_token']['httponly'])
        self.assertTrue(response.cookies['refresh_token']['httponly'])
        refreshed = self.client.post('/api/token/refresh/', {}, format='json')
        self.assertEqual(refreshed.status_code, 200)
        self.assertNotEqual(refreshed.cookies['refresh_token'].value, old_refresh)
        self.assertEqual(
            self.client.post('/api/token/refresh/', {}, format='json').status_code,
            200,
        )
        self.assert_refresh_token_rejected(old_refresh)

    def test_cookie_authentication_resolves_logged_in_user(self):
        user = self.make_active_user()
        login = self.client.post(
            '/api/login/',
            {'email': 'active.user@example.com', 'password': PASSWORD},
            format='json',
        )
        request = APIRequestFactory().get('/api/protected/')
        request.COOKIES['access_token'] = login.cookies['access_token'].value
        authenticated_user, _ = CookieJWTAuthentication().authenticate(request)
        self.assertEqual(authenticated_user, user)

    def test_logout_blacklists_refresh_token_and_clears_cookies(self):
        self.make_active_user()
        login = self.login_user('active.user@example.com')
        refresh_token = login.cookies['refresh_token'].value
        response = self.client.post('/api/logout/', {}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.cookies['access_token']['max-age'], 0)
        self.assertEqual(response.cookies['refresh_token']['max-age'], 0)
        self.assert_refresh_token_rejected(refresh_token)
        self.assertTrue(
            BlacklistedToken.objects.filter(token__token=refresh_token).exists()
        )

    def test_password_reset_request_and_confirmation(self):
        user = self.make_active_user()
        request = self.client.post(
            '/api/password_reset/', {'email': user.email}, format='json'
        )
        confirm = self.confirm_password_reset(self.password_reset_query())
        user.refresh_from_db()
        self.assertEqual(request.status_code, 200)
        self.assertIn('pages/auth/confirm_password.html', mail.outbox[0].body)
        self.assertEqual(confirm.status_code, 200)
        self.assertTrue(user.check_password('New$trong-Password_4971'))

    def test_password_reset_request_does_not_disclose_unknown_email(self):
        existing = self.client.post(
            '/api/password_reset/',
            {'email': 'existing@example.com'},
            format='json',
        )
        missing = self.client.post(
            '/api/password_reset/',
            {'email': 'missing@example.com'},
            format='json',
        )
        self.assertEqual(existing.status_code, missing.status_code)
        self.assertEqual(existing.data, missing.data)
        self.assertEqual(mail.outbox, [])
