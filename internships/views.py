import re

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import connections
from django.db.models import Case, F, IntegerField, Q, Value, When
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from applications.models import Application
from users.models import CollegeProfile

from .forms import InternshipForm
from .models import Internship, PracticeReview, SavedInternship
from .parsers.runner import SOURCE_NAMES
from .specialties import (
    DEPARTMENT_CHOICES,
    SPECIALTY_CHOICES,
    SPECIALTY_GROUPS,
)


def _is_approved_college(user) -> bool:
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    if user.role != 'college':
        return False
    return CollegeProfile.objects.filter(user=user, status='approved').exists()


def filter_catalog_text(internships, values, *fields):
    is_sqlite = connections[internships.db].vendor == 'sqlite'
    lookup = 'iregex' if is_sqlite else 'icontains'
    matches = Q()
    for value in values:
        pattern = re.escape(value) if is_sqlite else value
        for field in fields:
            matches |= Q(**{f'{field}__{lookup}': pattern})
    return internships.filter(matches).distinct()


def filter_catalog_cities(internships, cities):
    is_sqlite = connections[internships.db].vendor == 'sqlite'
    matches = Q()
    for city in cities:
        if is_sqlite:
            matches |= Q(city__iregex=rf'^\s*{re.escape(city)}\s*$')
        else:
            matches |= Q(city__iexact=city)
    return internships.filter(matches)


def home(request):
    base_published = Internship.objects.filter(is_published=True)
    internships = base_published.select_related(
        'practice_review', 'practice_review__college'
    ).prefetch_related('skills')

    query = request.GET.get('q', '').strip()
    department = request.GET.get('department', '')
    if department not in dict(DEPARTMENT_CHOICES):
        department = ''
    specialty = request.GET.get('specialty', '')
    if specialty not in dict(SPECIALTY_CHOICES):
        specialty = ''
    source = request.GET.get('source', '')
    available_sources = list(
        base_published.values_list('source_key', 'source_name').distinct().order_by('source_name')
    )
    source_map = {k: (v or SOURCE_NAMES.get(k, k)) for k, v in available_sources if k}
    if source not in source_map:
        source = ''

    courses = {str(value): value for value, _ in Internship.COURSE_CHOICES}
    course = courses.get(request.GET.get('course', ''))
    requested_cities = {city.strip().casefold() for city in request.GET.getlist('city')}
    selected_cities = [city for city, _ in Internship.CITY_CHOICES if city.casefold() in requested_cities]
    schedule = request.GET.get('schedule', '')
    if schedule not in dict(Internship.SCHEDULE_CHOICES):
        schedule = ''
    work_format = request.GET.get('work_format', '')
    if work_format not in dict(Internship.FORMAT_CHOICES):
        work_format = ''
    practice = request.GET.get('practice', '')
    if practice not in ('any', 'verified'):
        practice = ''
    paid_only = request.GET.get('paid') == '1'
    sort = request.GET.get('sort', 'newest')
    if sort not in ('newest', 'salary', 'college'):
        sort = 'newest'

    if query:
        internships = filter_catalog_text(
            internships,
            [query],
            'title',
            'company_name',
            'skills__name',
            'specialty',
            'source_name',
        )
    if department:
        internships = internships.filter(department=department)
    if specialty:
        internships = internships.filter(specialty=specialty)
    if source:
        internships = internships.filter(source_key=source)
    if course is not None:
        internships = internships.filter(
            Q(minimum_course__isnull=True) | Q(minimum_course__lte=course)
        )
    if selected_cities:
        internships = filter_catalog_cities(internships, selected_cities)
    if schedule:
        internships = internships.filter(schedule=schedule)
    if work_format:
        internships = internships.filter(work_format=work_format)
    if practice == 'any':
        internships = internships.filter(practice_review__isnull=False).exclude(practice_review__status='rejected')
    elif practice == 'verified':
        internships = internships.filter(practice_review__status='approved')
    if paid_only:
        internships = internships.filter(Q(salary__gt=0) | Q(salary_to__gt=0))

    if sort == 'salary':
        internships = internships.order_by(F('salary').desc(nulls_last=True), '-created_at')
    elif sort == 'college':
        internships = internships.annotate(
            college_priority=Case(
                When(origin='college', then=Value(2)),
                When(practice_review__status='approved', then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            )
        ).order_by('-college_priority', '-created_at')
    else:
        internships = internships.order_by('-created_at')

    paginator = Paginator(internships, 12)
    page_obj = paginator.get_page(request.GET.get('page'))
    page_items = list(page_obj.object_list)

    applied_internship_ids = set()
    saved_internship_ids = set()
    preferred_specialty = ''
    if request.user.is_authenticated and request.user.role == 'applicant':
        applied_internship_ids = set(
            Application.objects.filter(applicant=request.user).values_list('internship_id', flat=True)
        )
        saved_internship_ids = set(
            SavedInternship.objects.filter(user=request.user).values_list('internship_id', flat=True)
        )
        preferred_specialty = request.user.preferred_specialty

    has_extra_filters = bool(schedule or course or practice or paid_only)

    query_params = request.GET.copy()
    query_params.pop('page', None)
    pagination_query = query_params.urlencode()

    department_params = request.GET.copy()
    department_params.pop('page', None)
    department_params.pop('department', None)
    department_params.pop('specialty', None)
    department_base_query = department_params.urlencode()

    context = {
        'internships': page_items,
        'page_obj': page_obj,
        'total_found': paginator.count,
        'pagination_query': pagination_query,
        'department_base_query': department_base_query,
        'applied_internship_ids': applied_internship_ids,
        'saved_internship_ids': saved_internship_ids,
        'preferred_specialty': preferred_specialty,
        'selected_query': query,
        'has_filters': any((department, specialty, source, selected_cities, work_format, has_extra_filters)),
        'has_extra_filters': has_extra_filters,
        'selected_department': department,
        'selected_specialty': specialty,
        'selected_source': source,
        'selected_course': course,
        'selected_cities': selected_cities,
        'city_choices': Internship.CITY_CHOICES,
        'selected_schedule': schedule,
        'selected_work_format': work_format,
        'selected_practice': practice,
        'paid_only': paid_only,
        'selected_sort': sort,
        'department_choices': DEPARTMENT_CHOICES,
        'specialty_groups': SPECIALTY_GROUPS,
        'source_choices': sorted(source_map.items(), key=lambda x: (x[0] != 'college', x[1])),
        'course_choices': Internship.COURSE_CHOICES,
        'schedule_choices': Internship.SCHEDULE_CHOICES,
        'format_choices': Internship.FORMAT_CHOICES,
    }
    return render(request, 'internships/home.html', context)


def internship_detail(request, internship_id):
    internship = get_object_or_404(
        Internship.objects.select_related(
            'practice_review', 'practice_review__college'
        ).prefetch_related('skills'),
        pk=internship_id,
    )
    can_manage = _is_approved_college(request.user)
    if not internship.is_published and not can_manage:
        raise Http404('Стажировка не найдена.')
    if not can_manage:
        Internship.objects.filter(pk=internship.pk).update(views_count=F('views_count') + 1)
        internship.views_count += 1

    similar_internships = (
        Internship.objects.filter(specialty=internship.specialty, is_published=True)
        .exclude(pk=internship.pk)
        .order_by('-created_at')[:4]
    )
    existing_application = None
    is_saved = False
    if request.user.is_authenticated and request.user.role == 'applicant':
        existing_application = Application.objects.filter(
            applicant=request.user, internship=internship
        ).first()
        is_saved = SavedInternship.objects.filter(
            user=request.user, internship=internship
        ).exists()

    return render(
        request,
        'internships/internship_detail.html',
        {
            'internship': internship,
            'similar_internships': similar_internships,
            'existing_application': existing_application,
            'is_saved': is_saved,
            'can_manage': can_manage,
        },
    )


@login_required(login_url='login')
def saved_internships(request):
    if request.user.role != 'applicant':
        return redirect('profile')
    saved_items = SavedInternship.objects.filter(user=request.user).select_related('internship')
    applied_ids = set(
        Application.objects.filter(applicant=request.user).values_list('internship_id', flat=True)
    )
    return render(
        request,
        'internships/saved_internships.html',
        {'saved_items': saved_items, 'applied_ids': applied_ids},
    )


@login_required(login_url='login')
@require_POST
def toggle_saved_internship(request, internship_id):
    if request.user.role != 'applicant':
        return redirect('home')
    internship = get_object_or_404(Internship, pk=internship_id, is_published=True)
    saved, created = SavedInternship.objects.get_or_create(user=request.user, internship=internship)
    if created:
        messages.success(request, f'Стажировка «{internship.title}» добавлена в избранное.')
    else:
        saved.delete()
        messages.info(request, f'Стажировка «{internship.title}» убрана из избранного.')
    next_url = request.POST.get('next', '')
    if next_url and url_has_allowed_host_and_scheme(
        next_url, {request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(next_url)
    return redirect('internship_detail', internship_id=internship.pk)


@login_required(login_url='login')
def create_internship(request):
    if not _is_approved_college(request.user):
        return redirect('college_waiting' if request.user.role == 'college' else 'home')
    if request.method == 'POST':
        form = InternshipForm(request.POST)
        if form.is_valid():
            form.save(college_user=request.user)
            messages.success(request, 'Стажировка добавлена колледжем и опубликована в каталоге.')
            return redirect('college_dashboard')
    else:
        form = InternshipForm()
    return render(request, 'internships/create_internship.html', {'form': form})


@login_required(login_url='login')
def edit_internship(request, internship_id):
    if not _is_approved_college(request.user):
        return redirect('college_waiting' if request.user.role == 'college' else 'home')
    internship = get_object_or_404(Internship, pk=internship_id)
    if request.method == 'POST':
        form = InternshipForm(request.POST, instance=internship)
        if form.is_valid():
            form.save(college_user=request.user)
            messages.success(request, 'Изменения сохранены.')
            return redirect('college_dashboard')
    else:
        form = InternshipForm(instance=internship)
    return render(
        request,
        'internships/edit_internship.html',
        {'form': form, 'internship': internship},
    )


@login_required(login_url='login')
@require_POST
def duplicate_internship(request, internship_id):
    if not _is_approved_college(request.user):
        return redirect('home')
    original = get_object_or_404(Internship.objects.prefetch_related('skills'), pk=internship_id)
    copy = Internship.objects.create(
        company_name=original.company_name,
        title=f'{original.title} (копия)'[:200],
        specialty=original.specialty,
        department=original.department,
        origin='college',
        source_key='college',
        source_name='Колледж КМПО',
        source_url=original.source_url,
        added_by=request.user,
        city=original.city,
        minimum_course=original.minimum_course,
        salary=original.salary,
        salary_to=original.salary_to,
        schedule=original.schedule,
        duration=original.duration,
        work_format=original.work_format,
        deadline=original.deadline,
        spots_count=original.spots_count,
        is_published=False,
        requirements=original.requirements,
        conditions=original.conditions,
    )
    copy.skills.set(original.skills.all())
    messages.success(request, 'Создан черновик-копия стажировки. Отредактируйте и опубликуйте его.')
    return redirect('edit_internship', internship_id=copy.pk)


@login_required(login_url='login')
@require_POST
def set_internship_publication(request, internship_id):
    if not _is_approved_college(request.user):
        return redirect('home')
    internship = get_object_or_404(Internship, pk=internship_id)
    action = request.POST.get('publication')
    if action in ('publish', 'unpublish'):
        internship.is_published = action == 'publish'
        internship.save(update_fields=['is_published'])
        messages.success(
            request,
            'Стажировка опубликована.' if internship.is_published else 'Стажировка скрыта из каталога.',
        )
    return redirect(reverse('college_dashboard', query={'tab': 'unpublished' if not internship.is_published else internship.origin}))


@login_required(login_url='login')
@require_POST
def delete_internship(request, internship_id):
    if not _is_approved_college(request.user):
        return redirect('home')
    internship = get_object_or_404(Internship, pk=internship_id)
    internship.delete()
    messages.success(request, 'Стажировка удалена.')
    return redirect('college_dashboard')
