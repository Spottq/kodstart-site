from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('my/', views.my_internships, name='my_internships'),
    path('create/', views.create_internship, name='create_internship'),
    path('edit/<int:internship_id>/', views.edit_internship, name='edit_internship'),
    path('publication/<int:internship_id>/', views.set_internship_publication, name='set_internship_publication'),
    path('delete/<int:internship_id>/', views.delete_internship, name='delete_internship'),
]
