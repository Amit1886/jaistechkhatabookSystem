from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q
from allauth.account.auth_backends import AuthenticationBackend as AllauthAuthenticationBackend

User = get_user_model()

class EmailBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None or password is None:
            return None

        try:
            user = User.objects.get(Q(email__iexact=username) | Q(username__iexact=username))
        except (User.DoesNotExist, User.MultipleObjectsReturned):
            # Fallback to exact case if multiple returned or search by exact
            user = User.objects.filter(Q(email=username) | Q(username=username)).first()
            if not user:
                return None

        if user and user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None


class SafeAllauthAuthenticationBackend(AllauthAuthenticationBackend):
    """
    Guards against unhandled MultipleObjectsReturned exceptions when users exist
    with case-insensitive matching usernames or emails.
    """
    def _authenticate_by_username(self, **credentials):
        try:
            return super()._authenticate_by_username(**credentials)
        except User.MultipleObjectsReturned:
            username = credentials.get("username")
            password = credentials.get("password")
            if not username or not password:
                return None
            # Disambiguate by exact match or first matching valid password
            matches = User.objects.filter(Q(username=username) | Q(username__iexact=username))
            for candidate in matches:
                if self._check_password(candidate, password):
                    return candidate
            return None

    def _authenticate_by_email(self, **credentials):
        try:
            return super()._authenticate_by_email(**credentials)
        except User.MultipleObjectsReturned:
            email = credentials.get("email", credentials.get("username"))
            password = credentials.get("password")
            if not email or not password:
                return None
            matches = User.objects.filter(Q(email=email) | Q(email__iexact=email))
            for candidate in matches:
                if self._check_password(candidate, password):
                    return candidate
            return None

