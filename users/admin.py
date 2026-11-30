
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.urls import reverse
from applications.models import Notification
from .models import User, Resume, CollegeProfile, CompanyProfile, Skill


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'full_name', 'email', 'role', 'is_active')
    list_filter = ('role', 'is_active', 'is_staff', 'is_superuser')
    search_fields = ('username', 'full_name', 'email')
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Профиль', {'fields': ('full_name', 'role')}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('Профиль', {'fields': ('full_name', 'email', 'role')}),
    )


@admin.register(Resume)
class ResumeAdmin(admin.ModelAdmin):
    list_display = ('user', 'education', 'specialty', 'direction', 'updated_at')
    search_fields = ('user__full_name', 'user__username', 'education', 'specialty')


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
        profiles = list(queryset.exclude(status='approved').select_related('user'))
        if not profiles:
            return
        queryset.filter(pk__in=[profile.pk for profile in profiles]).update(status='approved')
        dashboard_url = reverse('college_dashboard')
        Notification.objects.bulk_create([
            Notification(
                user=profile.user,
                message=(
                    f'Ваша заявка представителя колледжа «{profile.college_name}» одобрена. '
                    'Теперь вам доступен кабинет колледжа.'
                ),
                link=dashboard_url,
            )
            for profile in profiles
        ])

    @admin.action(description='Отклонить выбранные заявки')
    def reject_applications(self, request, queryset):
        profiles = list(queryset.exclude(status='rejected').select_related('user'))
        if not profiles:
            return
        queryset.filter(pk__in=[profile.pk for profile in profiles]).update(status='rejected')
        waiting_url = reverse('college_waiting')
        Notification.objects.bulk_create([
            Notification(
                user=profile.user,
                message=f'Заявка представителя колледжа «{profile.college_name}» отклонена администратором.',
                link=waiting_url,
            )
            for profile in profiles
        ])


@admin.register(CompanyProfile)
class CompanyProfileAdmin(admin.ModelAdmin):
    list_display = ('name', 'user', 'city', 'is_verified', 'updated_at')
    list_filter = ('is_verified',)
    search_fields = ('name', 'user__full_name', 'tech_stack__name', 'city')


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ('name',)
    search_fields = ('name',)
