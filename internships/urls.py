from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('internship/<int:internship_id>/', views.internship_detail, name='internship_detail'),
    path('saved/', views.saved_internships, name='saved_internships'),
    path('saved/<int:internship_id>/toggle/', views.toggle_saved_internship, name='toggle_saved_internship'),
    path('my/', views.my_internships, name='my_internships'),
    path('create/', views.create_internship, name='create_internship'),
    path('edit/<int:internship_id>/', views.edit_internship, name='edit_internship'),
    path('duplicate/<int:internship_id>/', views.duplicate_internship, name='duplicate_internship'),
    path('publication/<int:internship_id>/', views.set_internship_publication, name='set_internship_publication'),
    path('delete/<int:internship_id>/', views.delete_internship, name='delete_internship'),
]
