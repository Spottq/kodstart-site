from django.contrib import admin
from django.urls import include, path

from internships import api_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('users/', include('users.urls')),
    path('', include('internships.urls')),
    path('applications/', include('applications.urls')),
    # JSON API для статического фронтенда (GitHub Pages)
    path('api/health/', api_views.api_health, name='api_health'),
    path('api/meta/', api_views.api_meta, name='api_meta'),
    path('api/internships/', api_views.api_internships, name='api_internships'),
    path('api/internships/<int:internship_id>/', api_views.api_internship_detail, name='api_internship_detail'),
    path('api/internships/<int:internship_id>/click/', api_views.api_internship_click, name='api_internship_click'),
    path('api/auth/register/', api_views.api_auth_register, name='api_auth_register'),
    path('api/auth/login/', api_views.api_auth_login, name='api_auth_login'),
    path('api/auth/logout/', api_views.api_auth_logout, name='api_auth_logout'),
    path('api/auth/me/', api_views.api_auth_me, name='api_auth_me'),
    path('api/saved/', api_views.api_saved_list, name='api_saved_list'),
    path('api/saved/<int:internship_id>/toggle/', api_views.api_saved_toggle, name='api_saved_toggle'),
    path('api/applications/', api_views.api_applications_list, name='api_applications_list'),
    path('api/applications/<int:application_id>/', api_views.api_application_detail, name='api_application_detail'),
    path('api/college/dashboard/', api_views.api_college_dashboard, name='api_college_dashboard'),
    path('api/college/internships/', api_views.api_college_create_internship, name='api_college_create_internship'),
    path('api/college/internships/<int:internship_id>/', api_views.api_college_internship_detail, name='api_college_internship_detail'),
    path('api/college/internships/<int:internship_id>/practice/', api_views.api_college_practice, name='api_college_practice'),
    path('api/college/parse/', api_views.api_college_parse, name='api_college_parse'),
]
