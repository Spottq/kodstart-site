from django.urls import path
from . import views

urlpatterns = [
    path('apply/<int:internship_id>/',views.apply_internship,name='apply_internship'),
    path('withdraw/<int:application_id>/', views.withdraw_application, name='withdraw_application'),
    path('my/',views.my_applications,name='my_applications'),
    path('employer/',views.employer_applications,name='employer_applications'),
    path('employer/<int:internship_id>/', views.employer_applications, name='internship_applications'),
    path('update-status/<int:application_id>/',views.update_application_status,name='update_application_status'),
    path('notifications/',views.my_notifications,name='my_notifications'),
    path('notifications/read/<int:notification_id>/',views.read_notification,name='read_notification'),
]
