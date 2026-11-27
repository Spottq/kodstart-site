
from django.contrib import admin
from .models import User, Resume, CollegeProfile


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('username', 'full_name', 'email', 'role', 'is_active')
    list_filter = ('role', 'is_active')
    search_fields = ('username', 'full_name', 'email')


@admin.register(Resume)
class ResumeAdmin(admin.ModelAdmin):
    list_display = ('user', 'education', 'specialty', 'direction', 'updated_at')
    search_fields = ('user__full_name', 'education', 'specialty')


@admin.register(CollegeProfile)
class CollegeProfileAdmin(admin.ModelAdmin):
    list_display = (
        'college_name',
        'user',
        'position',
        'contact_phone',
        'contact_email',
        'status',
        'created_at',
    )

    list_filter = ('status',)
    search_fields = (
        'college_name',
        'user__full_name',
        'contact_email',
    )

    readonly_fields = ('created_at',)

    actions = ['approve_applications', 'reject_applications']

    @admin.action(description='Одобрить выбранные заявки')
    def approve_applications(self, request, queryset):
        queryset.update(status='approved')

    @admin.action(description='Отклонить выбранные заявки')
    def reject_applications(self, request, queryset):
        queryset.update(status='rejected')
