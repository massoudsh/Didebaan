"""
URL configuration for Didebaan Fraud & Abuse Intelligence Engine.
Issue #4: API documentation via drf-spectacular (Swagger UI + ReDoc).
"""
from django.urls import path, include
from django.views.generic import RedirectView
from rest_framework.permissions import AllowAny
from rest_framework.authtoken.views import obtain_auth_token
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView
from aml.views import dashboard_view
from aml.console import console_view
from aml.admin import aml_admin_site

urlpatterns = [
    path('', dashboard_view),
    path('admin/', aml_admin_site.urls),

    # Single-origin console: the built React SPA, with SPA fallback for its routes.
    path('console/', console_view, name='console'),
    path('console/<path:asset>', console_view, name='console-asset'),
    path('demo/', RedirectView.as_view(url='/console/#demo', permanent=False), name='demo'),

    # Issue #4: OpenAPI schema + Swagger UI + ReDoc
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),

    # Token auth
    path('api/auth/token/', obtain_auth_token),

    # Session login for the DRF browsable API (adds the "Log in" link).
    path('api-auth/', include('rest_framework.urls')),

    # AML API endpoints
    path('api/', include('aml.urls')),
]
