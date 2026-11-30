from django.contrib import admin
from .models import Application, Notification


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ('applicant', 'internship', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('applicant__full_name', 'applicant__username', 'internship__title', 'internship__company')


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'message', 'is_read', 'created_at')
    list_filter = ('is_read', 'created_at')
    search_fields = ('user__full_name', 'user__username', 'message')
