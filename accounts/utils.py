import binascii

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from rest_framework import status
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from .emails import send_password_reset_email
from .serializers import LoginSerializer, PasswordResetConfirmSerializer

User = get_user_model()


def set_auth_cookies(response, access_token, refresh_token=None):
    set_auth_cookie(
        response, settings.JWT_ACCESS_COOKIE_NAME, access_token, 'ACCESS_TOKEN_LIFETIME'
    )
    if refresh_token:
        set_auth_cookie(
            response,
            settings.JWT_REFRESH_COOKIE_NAME,
            refresh_token,
            'REFRESH_TOKEN_LIFETIME',
        )


def set_auth_cookie(response, name, token, lifetime_name):
    lifetime = settings.SIMPLE_JWT[lifetime_name].total_seconds()
    response.set_cookie(
        name,
        str(token),
        max_age=int(lifetime),
        httponly=True,
        secure=settings.JWT_COOKIE_SECURE,
        samesite=settings.JWT_COOKIE_SAMESITE,
        path=settings.JWT_COOKIE_PATH,
    )


def clear_auth_cookies(response):
    response.delete_cookie(
        settings.JWT_ACCESS_COOKIE_NAME,
        path=settings.JWT_COOKIE_PATH,
        samesite=settings.JWT_COOKIE_SAMESITE,
    )
    response.delete_cookie(
        settings.JWT_REFRESH_COOKIE_NAME,
        path=settings.JWT_COOKIE_PATH,
        samesite=settings.JWT_COOKIE_SAMESITE,
    )


def get_user_from_uid(uid):
    user_id = force_str(urlsafe_base64_decode(uid))
    return User._default_manager.get(pk=user_id)


def get_valid_token_user(uid, token):
    try:
        user = get_user_from_uid(uid)
    except (binascii.Error, TypeError, ValueError, OverflowError, User.DoesNotExist):
        return None
    return user if default_token_generator.check_token(user, token) else None


def send_password_reset_for_email(email):
    user = User.objects.filter(
        email__iexact=email, is_active=True, is_email_verified=True
    ).first()
    if user:
        send_password_reset_email(user)


def authenticate_login_request(request):
    serializer = LoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    return authenticate(
        request,
        email=serializer.validated_data['email'],
        password=serializer.validated_data['password'],
    )


def create_login_response(user):
    refresh = RefreshToken.for_user(user)
    response = Response(
        {
            'detail': 'Login successful',
            'message': 'Login successful.',
            'user': {'id': user.pk, 'username': user.username},
        }
    )
    set_auth_cookies(response, refresh.access_token, refresh)
    return response


def refreshed_token_data(token):
    serializer = TokenRefreshSerializer(data={'refresh': token})
    try:
        serializer.is_valid(raise_exception=True)
    except TokenError:
        return None
    return serializer.validated_data


def create_refresh_response(token):
    token_data = refreshed_token_data(token)
    if token_data is None:
        return Response(
            {'detail': 'Refresh token is invalid or expired.'},
            status=status.HTTP_401_UNAUTHORIZED,
        )
    response = Response({'detail': 'Token refreshed', 'message': 'Token refreshed.'})
    set_auth_cookies(response, token_data['access'], token_data.get('refresh'))
    return response


def reset_user_password(user, data):
    serializer = PasswordResetConfirmSerializer(data=data, context={'user': user})
    serializer.is_valid(raise_exception=True)
    user.set_password(serializer.validated_data['new_password'])
    user.save(update_fields=['password'])
    return Response(
        {
            'detail': 'Your password has been successfully reset.',
            'message': 'Password successfully reset.',
        }
    )
