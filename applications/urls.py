from django.urls import path

from . import views

urlpatterns = [
    path('go/<int:internship_id>/', views.go_to_source, name='go_to_source'),
    path('apply/<int:internship_id>/', views.go_to_source, name='apply_internship'),
    path('update/<int:application_id>/', views.update_my_application, name='update_my_application'),
    path('withdraw/<int:application_id>/', views.withdraw_application, name='withdraw_application'),
    path('my/', views.my_applications, name='my_applications'),
    path('notifications/', views.my_notifications, name='my_notifications'),
    path('notifications/read/<int:notification_id>/', views.read_notification, name='read_notification'),
]
