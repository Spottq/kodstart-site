from django.contrib import admin
from .models import Internship, PracticeReview, SavedInternship


@admin.register(Internship)
class InternshipAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'company_profile',
        'city',
        'direction',
        'salary',
        'work_format',
        'is_published',
        'created_at',
    )

    list_filter = (
        'direction',
        'work_format',
        'is_published',
    )

    search_fields = (
        'title',
        'company_profile__name',
        'city',
    )


@admin.register(PracticeReview)
class PracticeReviewAdmin(admin.ModelAdmin):
    list_display = ('internship', 'college', 'status', 'documents_available', 'updated_at')
    list_filter = ('status', 'documents_available')
    search_fields = ('internship__title', 'college__college_name')


@admin.register(SavedInternship)
class SavedInternshipAdmin(admin.ModelAdmin):
    list_display = ('user', 'internship', 'created_at')
    search_fields = ('user__username', 'user__full_name', 'internship__title')
