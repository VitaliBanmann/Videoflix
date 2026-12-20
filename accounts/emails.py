from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode


def send_activation_email(user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    link = (
        f'{settings.FRONTEND_URL}/pages/auth/activate.html?uid={uid}' f'&token={token}'
    )
    send_action_email(
        user, link, 'Activate your Videoflix account', 'Activate your account'
    )


def send_password_reset_email(user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    link = (
        f'{settings.FRONTEND_URL}/pages/auth/confirm_password.html?uid={uid}'
        f'&token={token}'
    )
    send_action_email(
        user, link, 'Reset your Videoflix password', 'Reset your password'
    )


def send_action_email(user, link, subject, action):
    html = render_to_string(
        'accounts/action_email.html',
        {'link': link, 'action': action},
    )
    send_mail(
        subject,
        f'{action} by opening this link: {link}',
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
        html_message=html,
    )
