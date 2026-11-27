from django.contrib import admin
from .models import Internship

@admin.register(Internship)
class InternshipAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'company',
        'direction',
        'salary',
        'work_format',
        'employer',
        'created_at',
    )

    list_filter = (
        'direction',
        'work_format',
    )

    search_fields = (
        'title',
        'company',
    )