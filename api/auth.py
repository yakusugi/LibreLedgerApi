from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from .models import Group


class GroupTokenAuthentication(BaseAuthentication):
    """
    Authenticates requests using a Bearer group token.
    Returns the Group object as request.user.
    Usage: Authorization: Bearer <groupToken>
    """

    def authenticate(self, request):
        auth_header = request.headers.get('Authorization', '')
        if not auth_header.startswith('Bearer '):
            return None

        token = auth_header[7:].strip()
        if not token:
            return None

        try:
            # FIX: added is_deleted=False filter.
            # Previously a factory-reset group's token still authenticated
            # successfully because the is_deleted flag was never checked here.
            group = Group.objects.get(group_token=token, is_deleted=False)
        except Group.DoesNotExist:
            raise AuthenticationFailed('Invalid or expired group token.')

        return (group, token)

    def authenticate_header(self, request):
        return 'Bearer realm="LibreLedger API"'
