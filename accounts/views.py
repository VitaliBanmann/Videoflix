from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .emails import send_activation_email
from .serializers import PasswordResetRequestSerializer, RegistrationSerializer
from .utils import (
    authenticate_login_request,
    clear_auth_cookies,
    create_login_response,
    create_refresh_response,
    get_valid_token_user,
    reset_user_password,
    send_password_reset_for_email,
)


class PublicAuthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]


class RegisterView(PublicAuthView):
    def post(self, request):
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            user = serializer.save()
            send_activation_email(user)
        return Response(
            {
                'message': 'Registration successful. Please check your email.',
                'user': {'id': user.pk, 'email': user.email},
            },
            status=status.HTTP_201_CREATED,
        )


class ActivateView(PublicAuthView):
    def get(self, request, uid, token):
        user = get_valid_token_user(uid, token)
        if user is None:
            return Response(
                {'message': 'Invalid or expired activation link.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.is_active = True
        user.is_email_verified = True
        user.email_verified_at = timezone.now()
        user.save(update_fields=['is_active', 'is_email_verified', 'email_verified_at'])
        return Response({'message': 'Account successfully activated.'})


class LoginView(PublicAuthView):
    def post(self, request):
        user = authenticate_login_request(request)
        if user is None or not user.is_email_verified:
            return Response(
                {'message': 'Invalid email or password.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        return create_login_response(user)


class LogoutView(PublicAuthView):
    def post(self, request):
        token = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME)
        response = Response({'detail': 'Logout successful.', 'message': 'Logged out.'})
        try:
            if not token:
                raise TokenError('Refresh token is missing.')
            RefreshToken(token).blacklist()
        except TokenError as error:
            response = Response(
                {'detail': str(error)}, status=status.HTTP_400_BAD_REQUEST
            )
        clear_auth_cookies(response)
        return response


class CookieTokenRefreshView(PublicAuthView):
    def post(self, request):
        token = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME)
        if not token:
            return Response(
                {'detail': 'Refresh token is missing.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return create_refresh_response(token)


class PasswordResetView(PublicAuthView):
    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        send_password_reset_for_email(serializer.validated_data['email'])
        message = 'If an account exists, a password reset email has been sent.'
        return Response({'detail': message, 'message': message})


class PasswordConfirmView(PublicAuthView):
    def post(self, request, uid, token):
        user = get_valid_token_user(uid, token)
        if user is None:
            return Response(
                {'message': 'Invalid or expired password reset link.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return reset_user_password(user, request.data)
