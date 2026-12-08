"""Human-readable authentication errors for the DRF browsable API.

JSON clients keep DRF's machine-readable messages. Browser requests (the ones
that render the browsable API) get a Persian explanation and the exact login
URL, so an anonymous visitor never lands on a bare "403 Forbidden" dead end.
"""
from rest_framework.exceptions import NotAuthenticated, PermissionDenied
from rest_framework.views import exception_handler

LOGIN_HINT = (
    'برای دیدن این بخش ابتدا وارد شوید. از پیوند «Log in» بالای همین صفحه '
    'یا نشانی /api-auth/login/ استفاده کنید.'
)
ROLE_HINT = (
    'نقش حساب شما اجازهٔ این عملیات را ندارد. با سرپرست یا افسر انطباق تماس بگیرید.'
)


def aml_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    request = context.get('request')
    accept = (request.headers.get('Accept', '') if request is not None else '')
    is_browser = 'text/html' in accept

    if is_browser and response.status_code in (401, 403):
        if isinstance(exc, PermissionDenied) and not isinstance(exc, NotAuthenticated):
            response.data = {'detail': ROLE_HINT}
        else:
            response.data = {'detail': LOGIN_HINT}

    return response
