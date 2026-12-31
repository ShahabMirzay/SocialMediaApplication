from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from twilio.base.exceptions import TwilioRestException

from SocialMediaApp.request_logging import AccessLogMiddleware

from .models import PhoneVerificationForm


class AccessLogTests(TestCase):
    def test_log_omits_query_string(self):
        from django.http import HttpResponse
        from django.test import RequestFactory

        request = RequestFactory().get('/login/?token=do-not-log')
        middleware = AccessLogMiddleware(lambda request: HttpResponse(status=200))
        with self.assertLogs('socialmedia.access', level='INFO') as logs:
            middleware(request)
        self.assertIn("GET '/login/' 200", logs.output[0])
        self.assertNotIn('do-not-log', logs.output[0])


class LoginViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('testuser', password='S3cure-pass-123')

    def test_login_page_renders_form_with_csrf(self):
        response = self.client.get('/login/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'csrfmiddlewaretoken')

    def test_wrong_password_does_not_log_in(self):
        response = self.client.post('/login/', {'username': 'testuser', 'password': 'wrong'})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_correct_password_logs_in(self):
        self.client.post('/login/', {'username': 'testuser', 'password': 'S3cure-pass-123'})
        self.assertIn('_auth_user_id', self.client.session)

    def test_password_is_stored_hashed(self):
        self.assertNotEqual(self.user.password, 'S3cure-pass-123')
        self.assertTrue(self.user.password.startswith('pbkdf2_sha256$'))

    def test_successful_login_redirects_to_profile_welcome(self):
        response = self.client.post('/login/', {'username': 'testuser', 'password': 'S3cure-pass-123'}, follow=True)
        self.assertRedirects(response, '/profile/')
        self.assertContains(response, 'Welcome, testuser!')


class SignUpTests(TestCase):
    def setUp(self):
        self.data = {
            'username': 'newuser',
            'email': 'newuser@example.com',
            'password1': 'S3cure-pass-123',
            'password2': 'S3cure-pass-123',
        }

    def test_signup_page_and_login_link(self):
        response = self.client.get(reverse('login'))
        self.assertContains(response, reverse('signup'))
        response = self.client.get(reverse('signup'))
        self.assertContains(response, 'csrfmiddlewaretoken')
        for field in ('username', 'email', 'password1', 'password2'):
            self.assertContains(response, f'name="{field}"', count=1)
            self.assertContains(response, f'for="id_{field}"', count=1)
        self.assertContains(response, 'type="password" name="password1"')
        self.assertContains(response, 'type="password" name="password2"')

    def test_invalid_form_preserves_username_and_email_but_not_passwords(self):
        response = self.client.post(reverse('signup'), {
            **self.data,
            'password2': 'different-password',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="newuser"')
        self.assertContains(response, 'value="newuser@example.com"')
        self.assertNotContains(response, self.data['password1'])
        self.assertNotContains(response, 'different-password')
        self.assertContains(response, response.context['form'].errors['password2'][0])

    def test_signup_creates_user_with_hashed_password_and_can_log_in(self):
        response = self.client.post(reverse('signup'), self.data)
        self.assertRedirects(response, reverse('login'))
        user = User.objects.get(username='newuser')
        self.assertEqual(user.email, self.data['email'])
        self.assertNotEqual(user.password, self.data['password1'])
        self.assertTrue(user.check_password(self.data['password1']))
        response = self.client.post(reverse('login'), {
            'username': self.data['username'],
            'password': self.data['password1'],
        })
        self.assertRedirects(response, reverse('profile'))

    def test_invalid_registration_does_not_create_user(self):
        cases = [
            ({'email': ''}, 'email'),
            ({'email': 'not-an-email'}, 'email'),
            ({'password2': 'different-password'}, 'password2'),
            ({'password1': '123', 'password2': '123'}, 'password2'),
        ]
        for changes, field in cases:
            with self.subTest(changes=changes):
                response = self.client.post(reverse('signup'), {**self.data, **changes})
                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context['form'].errors)
                self.assertContains(response, response.context['form'].errors[field][0])
                self.assertFalse(User.objects.filter(username='newuser').exists())

    def test_duplicate_username_does_not_create_user(self):
        User.objects.create_user(username='newuser', password='existing-password')
        response = self.client.post(reverse('signup'), self.data)
        self.assertEqual(response.status_code, 200)
        self.assertIn('username', response.context['form'].errors)
        self.assertContains(response, response.context['form'].errors['username'][0])
        self.assertEqual(User.objects.filter(username='newuser').count(), 1)


@override_settings(
    PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'],
    TWILIO_ACCOUNT_SID='test-sid',
    TWILIO_AUTH_TOKEN='test-token',
    TWILIO_PHONE_NUMBER='+15550000000',
)
class PhoneVerificationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('phoneuser', password='test-password')
        self.client.force_login(self.user)
        self.phone = '+15551234567'

    def send_code(self, twilio):
        response = self.client.post(reverse('phone_verification'), {'phone_number': self.phone})
        self.assertRedirects(response, reverse('verify_otp'))
        body = twilio.return_value.messages.create.call_args.kwargs['body']
        return body.rsplit(' ', 1)[-1]

    @patch('accounts.views.Client')
    def test_send_and_verify_code_once(self, twilio):
        code = self.send_code(twilio)
        verification = PhoneVerificationForm.objects.get(user=self.user)
        self.assertNotEqual(verification.otp_code, code)
        self.assertFalse(verification.is_verified)
        self.assertContains(self.client.get(reverse('verify_otp')), 'csrfmiddlewaretoken')

        response = self.client.post(reverse('verify_otp'), {'code': code}, follow=True)
        self.assertRedirects(response, reverse('profile'))
        self.assertContains(response, 'Your phone number has been verified.')
        verification.refresh_from_db()
        self.assertTrue(verification.is_verified)
        self.assertEqual(verification.otp_code, '')
        self.assertContains(self.client.post(reverse('verify_otp'), {'code': code}), 'Invalid or expired code')

    @patch('accounts.views.Client')
    def test_wrong_and_expired_codes_do_not_verify(self, twilio):
        code = self.send_code(twilio)
        wrong_code = '000000' if code != '000000' else '000001'
        response = self.client.post(reverse('verify_otp'), {'code': wrong_code})
        self.assertContains(response, 'Invalid or expired code')
        verification = PhoneVerificationForm.objects.get(user=self.user)
        self.assertEqual(verification.failed_attempts, 1)
        verification.otp_expires_at = timezone.now() - timedelta(seconds=1)
        verification.save()
        self.assertContains(self.client.post(reverse('verify_otp'), {'code': code}), 'Invalid or expired code')
        verification.refresh_from_db()
        self.assertFalse(verification.is_verified)

    @patch('accounts.views.Client')
    def test_guess_limit_and_resend_cooldown(self, twilio):
        code = self.send_code(twilio)
        wrong_code = '000000' if code != '000000' else '000001'
        for _ in range(5):
            self.client.post(reverse('verify_otp'), {'code': wrong_code})
        self.assertContains(self.client.post(reverse('verify_otp'), {'code': code}), 'Invalid or expired code')
        response = self.client.post(reverse('phone_verification'), {'phone_number': self.phone})
        self.assertContains(response, 'Please wait one minute')
        self.assertEqual(twilio.return_value.messages.create.call_count, 1)
        verification = PhoneVerificationForm.objects.get(user=self.user)
        verification.otp_sent_at = timezone.now() - timedelta(minutes=1)
        verification.save()
        new_code = self.send_code(twilio)
        self.assertRedirects(self.client.post(reverse('verify_otp'), {'code': new_code}), reverse('profile'))

    @patch('accounts.views.Client')
    def test_invalid_phone_and_send_failure(self, twilio):
        response = self.client.post(reverse('phone_verification'), {'phone_number': '123'})
        self.assertContains(response, 'Enter a phone number in international format')
        twilio.assert_not_called()
        twilio.return_value.messages.create.side_effect = TwilioRestException(status=400, uri='/test')
        with self.assertLogs('accounts.views', level='ERROR'):
            response = self.client.post(reverse('phone_verification'), {'phone_number': self.phone})
        self.assertContains(response, 'Could not send the code')
        verification = PhoneVerificationForm.objects.get(user=self.user)
        self.assertEqual(verification.otp_code, '')

    def test_no_code_and_anonymous_user(self):
        self.assertContains(self.client.post(reverse('verify_otp'), {'code': '123456'}), 'Invalid or expired code')
        self.client.logout()
        for name in ('phone_verification', 'verify_otp'):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response.url.startswith(reverse('login')))
