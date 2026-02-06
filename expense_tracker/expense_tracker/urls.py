"""
URL configuration for expense_tracker project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path, re_path
from django.views.generic import RedirectView

from expenses.views import (
    RegisterView, DashboardView, profile_view, change_password, export_data,
    handler400, handler403, handler404, handler500
)
from expenses.auth_views import CustomLoginView

# Custom error handlers
handler400 = 'expenses.views.handler400'
handler403 = 'expenses.views.handler403'
handler404 = 'expenses.views.handler404'
handler500 = 'expenses.views.handler500'

# Serve media files in development
if settings.DEBUG:
    from django.conf.urls.static import static
    urlpatterns = static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT) + [
        # Your existing URL patterns here
    ]
else:
    urlpatterns = []

urlpatterns = [
    # Admin site
    path('admin/', admin.site.urls),
    
    # Include expenses app URLs with namespace
    path('expenses/', include('expenses.urls', namespace='expenses')),
    
    # Dashboard (home page) - redirect to the dashboard
    path('', RedirectView.as_view(url='/expenses/dashboard/'), name='home'),
    path('dashboard/', RedirectView.as_view(url='/expenses/dashboard/'), name='dashboard_redirect'),
    
    # Authentication
    path('login/', CustomLoginView.as_view(
        template_name='expenses/login.html',
        redirect_authenticated_user=True,
        next_page='/expenses/dashboard/'
    ), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='expenses:login'), name='logout'),
    path('accounts/register/', RegisterView.as_view(), name='register'),
    
    # Password change
    path('password-change/',
        auth_views.PasswordChangeView.as_view(
            template_name='registration/password_change.html',
            success_url='/password-change/done/'
        ), name='password_change'),
    path('password-change/done/',
        auth_views.PasswordChangeDoneView.as_view(
            template_name='registration/password_change_done.html'
        ), name='password_change_done'),
        
    # Password reset
    path('password-reset/',
        auth_views.PasswordResetView.as_view(
            template_name='registration/password_reset.html',
            email_template_name='registration/password_reset_email.html',
            subject_template_name='registration/password_reset_subject.txt',
            success_url='/password-reset/done/'
        ),
        name='password_reset'
    ),
    path('password-reset/done/',
        auth_views.PasswordResetDoneView.as_view(
            template_name='registration/password_reset_done.html'
        ),
        name='password_reset_done'
    ),
    path('password-reset-confirm/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            template_name='registration/password_reset_confirm.html',
            success_url='/password-reset/complete/'
        ),
        name='password_reset_confirm'
    ),
    path('password-reset/complete/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='registration/password_reset_complete.html'
        ),
        name='password_reset_complete'
    ),
    
    # Profile
    path('profile/', profile_view, name='profile'),
    path('profile/change-password/', change_password, name='change_password'),
    path('profile/delete-account/', profile_view, name='delete_account'),  # Will be handled by profile_view with POST check
    
    # App URLs
    path('expenses/', include('expenses.urls')),
    
    # API URLs (for future API development)
    path('api/', include('expenses.api.urls', namespace='api')),
    
    # Redirect accounts/ URLs to the root
    path('accounts/', RedirectView.as_view(url='/', permanent=True)),
    
    # Favicon (browser tab icon)
    path('favicon.ico', RedirectView.as_view(
        url=settings.STATIC_URL + 'img/favicon.ico',
        permanent=True
    )),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    
    # Debug toolbar
    import debug_toolbar
    urlpatterns = [
        path('__debug__/', include(debug_toolbar.urls)),
    ] + urlpatterns
