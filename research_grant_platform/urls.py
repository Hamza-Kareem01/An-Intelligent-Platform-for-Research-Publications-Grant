"""
URL configuration for research_grant_platform project.
"""

from research import views
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import views as auth_views

urlpatterns = [
    path('admin/', admin.site.urls),

    # Custom styled login — MUST come before accounts/ include
    path('accounts/login/', auth_views.LoginView.as_view(
        template_name='registration/login.html'
    ), name='login'),

    # All other django auth URLs (logout, password reset, etc.)
    path('accounts/', include('django.contrib.auth.urls')),

    path('research/', include('research.urls')),
    path('users/', include('users.urls')),
    path('about/', views.about_page, name='about_page'),
    path('', views.landing_page, name='home'),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)