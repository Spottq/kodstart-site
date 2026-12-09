from django.contrib import admin

from .models import Internship, ParseRun, PracticeReview, SavedInternship


@admin.register(Internship)
class InternshipAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'company_name',
        'specialty',
        'department',
        'origin',
        'source_name',
        'clicks_count',
        'is_published',
        'created_at',
    )
    list_filter = (
        'origin',
        'source_key',
        'department',
        'specialty',
        'work_format',
        'is_published',
    )
    search_fields = (
        'title',
        'company_name',
        'city',
        'source_name',
        'external_id',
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


@admin.register(ParseRun)
class ParseRunAdmin(admin.ModelAdmin):
    list_display = (
        'source_name',
        'status',
        'fetched_count',
        'saved_count',
        'updated_count',
        'filtered_out_count',
        'started_at',
    )
    list_filter = ('status', 'source_key')
    search_fields = ('source_name', 'error_message')
