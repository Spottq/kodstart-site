import re

from django.contrib import messages
from django.db import connections
from django.db.models import Count, Q
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from .models import Internship
from .forms import InternshipForm


CATALOG_CITIES = (
    'Москва',
    'Санкт-Петербург',
    'Новосибирск',
    'Екатеринбург',
    'Казань',
    'Красноярск',
    'Нижний Новгород',
    'Челябинск',
    'Уфа',
    'Краснодар',
    'Самара',
    'Ростов-на-Дону',
    'Омск',
    'Воронеж',
    'Пермь',
)


def filter_catalog_text(internships, values, *fields):
    is_sqlite = connections[internships.db].vendor == 'sqlite'
    lookup = 'iregex' if is_sqlite else 'icontains'
    matches = Q()
    for value in values:
        pattern = re.escape(value) if is_sqlite else value
        for field in fields:
            matches |= Q(**{f'{field}__{lookup}': pattern})
    return internships.filter(matches)


def home(request):
    internships = Internship.objects.filter(is_published=True).order_by('-created_at')
    query = request.GET.get('q', '').strip()
    direction = request.GET.get('direction', '')
    language = request.GET.get('language', '')
    courses = {str(value): value for value, _ in Internship.COURSE_CHOICES}
    course = courses.get(request.GET.get('course', ''))
    requested_cities = {city.strip().casefold() for city in request.GET.getlist('city')}
    selected_cities = [city for city in CATALOG_CITIES if city.casefold() in requested_cities]
    schedule = request.GET.get('schedule', '')
    work_format = request.GET.get('work_format', '')
    if query:
        internships = filter_catalog_text(internships, [query], 'title', 'company')
    if direction:
        internships = internships.filter(direction=direction)
    if language:
        internships = internships.filter(language=language)
    if course is not None:
        internships = internships.filter(
            Q(minimum_course__isnull=True) | Q(minimum_course__lte=course)
        )
    if selected_cities:
        internships = filter_catalog_text(internships, selected_cities, 'city')
    if schedule:
        internships = internships.filter(schedule=schedule)
    if work_format:
        internships = internships.filter(work_format=work_format)
    has_extra_filters = bool(schedule or work_format)
    context = {
        'internships': internships,
        'selected_query': query,
        'has_filters': any((direction, language, course, selected_cities, has_extra_filters)),
        'has_extra_filters': has_extra_filters,
        'selected_direction': direction,
        'selected_language': language,
        'selected_course': course,
        'selected_cities': selected_cities,
        'city_choices': CATALOG_CITIES,
        'selected_schedule': schedule,
        'selected_work_format': work_format,
        'direction_choices': Internship.DIRECTION_CHOICES,
        'language_choices': Internship.LANGUAGE_CHOICES,
        'course_choices': Internship.COURSE_CHOICES,
        'schedule_choices': Internship.SCHEDULE_CHOICES,
        'format_choices': Internship.FORMAT_CHOICES,
    }
    return render(request, 'internships/home.html', context)

@login_required(login_url='login')
def my_internships(request):
    if request.user.role != 'employer':
        return redirect('home')
    internships = list(
        Internship.objects.filter(employer=request.user)
        .annotate(application_count=Count('applications'))
        .order_by('-created_at')
    )
    return render(
        request,
        'internships/my_internships.html',
        {
            'internships': internships,
            'published_count': sum(internship.is_published for internship in internships),
            'application_count': sum(internship.application_count for internship in internships),
        },
    )

@login_required(login_url='login')
def create_internship(request):
    if request.user.role != 'employer':
        return redirect('home')
    if request.method == 'POST':
        form = InternshipForm(request.POST)
        if form.is_valid():
            internship = form.save(commit=False)
            internship.employer = request.user
            internship.save()
            messages.success(request, 'Стажировка опубликована и доступна в каталоге.')
            return redirect('my_internships')
    else:
        form = InternshipForm()
    return render(
        request,
        'internships/create_internship.html',
        {'form': form}
    )

@login_required(login_url='login')
def edit_internship(request, internship_id):
    if request.user.role != 'employer':
        return redirect('home')
    internship = get_object_or_404(Internship, pk=internship_id, employer=request.user)
    if request.method == 'POST':
        form = InternshipForm(request.POST, instance=internship)
        if form.is_valid():
            form.save()
            messages.success(request, 'Изменения сохранены.')
            return redirect('my_internships')
    else:
        form = InternshipForm(instance=internship)
    return render(
        request,
        'internships/edit_internship.html',
        {'form': form, 'internship': internship},
    )

@login_required(login_url='login')
@require_POST
def set_internship_publication(request, internship_id):
    if request.user.role != 'employer':
        return redirect('home')
    internship = get_object_or_404(Internship, pk=internship_id, employer=request.user)
    action = request.POST.get('publication')
    if action in ('publish', 'unpublish'):
        internship.is_published = action == 'publish'
        internship.save(update_fields=['is_published'])
        messages.success(request, 'Стажировка опубликована.' if internship.is_published else 'Стажировка снята с публикации.')
    return redirect('my_internships')


@login_required(login_url='login')
def delete_internship(request, internship_id):
    if request.user.role != 'employer':
        return redirect('home')
    internship = get_object_or_404(
        Internship,
        pk=internship_id,
        employer=request.user
    )
    if request.method == 'POST':
        internship.delete()
        messages.success(request, 'Стажировка удалена.')
    return redirect('my_internships')
