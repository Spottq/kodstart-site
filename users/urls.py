from django.urls import path

from . import views

urlpatterns = [
    path('register/', views.register, name='register'),
    path('login/', views.user_login, name='login'),
    path('profile/', views.profile, name='profile'),
    path('logout/', views.user_logout, name='logout'),
    path('college/', views.college_dashboard, name='college_dashboard'),
    path('college/waiting/', views.college_waiting, name='college_waiting'),
    path('college/parse/', views.trigger_parse, name='trigger_parse'),
    path(
        'college/update/<int:internship_id>/',
        views.update_practice_status,
        name='update_practice_status',
    ),
]
