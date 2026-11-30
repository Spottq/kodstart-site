import re

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import connections
from django.db.models import Case, Count, F, IntegerField, Q, Value, When
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from applications.models import Application
from users.models import CompanyProfile, Resume

from .forms import InternshipForm
from .models import Internship, PracticeReview, SavedInternship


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


def _compute_recommended_ids(user, internships):
    if not user.is_authenticated or user.role != 'applicant':
        return set()
    resume = Resume.objects.prefetch_related('skills').filter(user=user).first()
    if not resume:
        return set()
    resume_skills = {s.casefold() for s in resume.skills_list()}
    resume_direction = resume.direction.strip().casefold()
    resume_city = resume.city.strip().casefold()
    recommended = set()
    for item in internships:
        if resume.course and item.minimum_course and resume.course < item.minimum_course:
            continue
        score = 0
        if resume_direction and (
            resume_direction in item.direction.casefold()
            or resume_direction in item.get_direction_display().casefold()
        ):
            score += 2
        if resume_city and item.city and resume_city == item.city.strip().casefold():
            score += 1
        item_skills = {s.casefold() for s in item.skills_list()}
        if resume_skills and item_skills and (resume_skills & item_skills):
            score += 2
        if resume.looking_for_practice and item.practice_available and item.practice_status != 'rejected':
            score += 1
        if score >= 2:
            recommended.add(item.id)
    return recommended


def home(request):
    base_published = Internship.objects.filter(is_published=True)
    internships = base_published.select_related(
        'company_profile', 'company_profile__user', 'practice_review', 'practice_review__college'
    ).prefetch_related('skills')

    query = request.GET.get('q', '').strip()
    direction = request.GET.get('direction', '')
    if direction not in dict(Internship.DIRECTION_CHOICES):
        direction = ''
    language = request.GET.get('language', '')
    if language not in dict(Internship.LANGUAGE_CHOICES):
        language = ''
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
    entry_level = request.GET.get('entry_level', '')
    if entry_level not in dict(Internship.ENTRY_LEVEL_CHOICES):
        entry_level = ''
    practice = request.GET.get('practice', '')
    if practice not in ('any', 'verified'):
        practice = ''
    paid_only = request.GET.get('paid') == '1'
    sort = request.GET.get('sort', 'newest')
    if sort not in ('newest', 'salary', 'practice'):
        sort = 'newest'

    if query:
        internships = filter_catalog_text(internships, [query], 'title', 'company_profile__name', 'skills__name')
    if direction:
        internships = internships.filter(direction=direction)
    if language:
        internships = internships.filter(language=language)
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
    if entry_level:
        internships = internships.filter(entry_level=entry_level)
    if practice == 'any':
        internships = internships.filter(practice_review__isnull=False).exclude(practice_review__status='rejected')
    elif practice == 'verified':
        internships = internships.filter(practice_review__status='approved')
    if paid_only:
        internships = internships.filter(salary__gt=0)

    if sort == 'salary':
        internships = internships.order_by('-salary', '-created_at')
    elif sort == 'practice':
        internships = internships.annotate(
            has_practice=Case(
                When(practice_review__isnull=False, then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            )
        ).order_by('-has_practice', '-created_at')
    else:
        internships = internships.order_by('-created_at')

    paginator = Paginator(internships, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    page_items = list(page_obj.object_list)

    applied_internship_ids = set()
    saved_internship_ids = set()
    if request.user.is_authenticated and request.user.role == 'applicant':
        applied_internship_ids = set(
            Application.objects.filter(applicant=request.user).values_list('internship_id', flat=True)
        )
        saved_internship_ids = set(
            SavedInternship.objects.filter(user=request.user).values_list('internship_id', flat=True)
        )

    recommended_internship_ids = _compute_recommended_ids(request.user, page_items)
    has_extra_filters = bool(schedule or work_format or entry_level or practice or paid_only)

    query_params = request.GET.copy()
    query_params.pop('page', None)
    pagination_query = query_params.urlencode()

    context = {
        'internships': page_items,
        'page_obj': page_obj,
        'total_found': paginator.count,
        'pagination_query': pagination_query,
        'applied_internship_ids': applied_internship_ids,
        'saved_internship_ids': saved_internship_ids,
        'recommended_internship_ids': recommended_internship_ids,
        'selected_query': query,
        'has_filters': any((direction, language, course, selected_cities, has_extra_filters)),
        'has_extra_filters': has_extra_filters,
        'selected_direction': direction,
        'selected_language': language,
        'selected_course': course,
        'selected_cities': selected_cities,
        'city_choices': Internship.CITY_CHOICES,
        'selected_schedule': schedule,
        'selected_work_format': work_format,
        'selected_entry_level': entry_level,
        'selected_practice': practice,
        'paid_only': paid_only,
        'selected_sort': sort,
        'direction_choices': Internship.DIRECTION_CHOICES,
        'language_choices': Internship.LANGUAGE_CHOICES,
        'course_choices': Internship.COURSE_CHOICES,
        'schedule_choices': Internship.SCHEDULE_CHOICES,
        'format_choices': Internship.FORMAT_CHOICES,
        'entry_level_choices': Internship.ENTRY_LEVEL_CHOICES,
    }
    return render(request, 'internships/home.html', context)


def internship_detail(request, internship_id):
    internship = get_object_or_404(
        Internship.objects.select_related(
            'company_profile', 'company_profile__user', 'practice_review', 'practice_review__college'
        ).prefetch_related('skills', 'company_profile__tech_stack'),
        pk=internship_id,
    )
    is_owner = request.user.is_authenticated and request.user_id == internship.employer_id
    if not internship.is_published and not is_owner:
        raise Http404('Стажировка не найдена.')
    if not is_owner:
        Internship.objects.filter(pk=internship.pk).update(views_count=F('views_count') + 1)
        internship.views_count += 1

    company_profile = internship.company_profile
    other_company_internships = (
        Internship.objects.filter(company_profile=company_profile, is_published=True)
        .exclude(pk=internship.pk)
        .order_by('-created_at')[:3]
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
            'company_profile': company_profile,
            'other_company_internships': other_company_internships,
            'existing_application': existing_application,
            'is_saved': is_saved,
            'is_owner': is_owner,
        },
    )


@login_required(login_url='login')
def saved_internships(request):
    if request.user.role != 'applicant':
        return redirect('profile')
    saved_items = SavedInternship.objects.filter(user=request.user).select_related(
        'internship', 'internship__company_profile'
    )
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
def my_internships(request):
    if request.user.role != 'employer':
        return redirect('home')
    all_internships = list(
        Internship.objects.filter(company_profile__user=request.user)
        .select_related('company_profile', 'practice_review', 'practice_review__college')
        .annotate(
            application_count=Count('applications'),
            new_application_count=Count(
                'applications',
                filter=Q(applications__is_viewed_by_employer=False),
            ),
        )
        .order_by('-created_at')
    )
    status_filter = request.GET.get('status', 'all')
    if status_filter not in ('all', 'published', 'unpublished', 'practice_pending'):
        status_filter = 'all'

    if status_filter == 'published':
        filtered = [i for i in all_internships if i.is_published]
    elif status_filter == 'unpublished':
        filtered = [i for i in all_internships if not i.is_published]
    elif status_filter == 'practice_pending':
        filtered = [i for i in all_internships if i.practice_available and i.practice_status == 'pending']
    else:
        filtered = all_internships

    total_views = sum(i.views_count for i in all_internships)
    total_apps = sum(i.application_count for i in all_internships)
    conversion = round((total_apps / total_views) * 100, 1) if total_views else 0

    company_profile = CompanyProfile.objects.filter(user=request.user).first()
    return render(
        request,
        'internships/my_internships.html',
        {
            'internships': filtered,
            'total_count': len(all_internships),
            'published_count': sum(i.is_published for i in all_internships),
            'application_count': total_apps,
            'new_application_count': sum(i.new_application_count for i in all_internships),
            'total_views': total_views,
            'conversion_rate': conversion,
            'status_filter': status_filter,
            'company_profile': company_profile,
        },
    )


@login_required(login_url='login')
def create_internship(request):
    if request.user.role != 'employer':
        return redirect('home')
    if request.method == 'POST':
        form = InternshipForm(request.POST)
        if form.is_valid():
            form.save(employer=request.user)
            messages.success(request, 'Стажировка опубликована и доступна в каталоге.')
            return redirect('my_internships')
    else:
        initial = {}
        company_profile = CompanyProfile.objects.prefetch_related('tech_stack').filter(user=request.user).first()
        if company_profile:
            initial = {
                'company': company_profile.name,
                'city': company_profile.city,
                'skills': ', '.join(company_profile.stack_list()),
            }
        form = InternshipForm(initial=initial)
    return render(
        request,
        'internships/create_internship.html',
        {'form': form}
    )


@login_required(login_url='login')
def edit_internship(request, internship_id):
    if request.user.role != 'employer':
        return redirect('home')
    internship = get_object_or_404(Internship, pk=internship_id, company_profile__user=request.user)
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
def duplicate_internship(request, internship_id):
    if request.user.role != 'employer':
        return redirect('home')
    original = get_object_or_404(
        Internship.objects.prefetch_related('skills'),
        pk=internship_id,
        company_profile__user=request.user,
    )
    copy = Internship.objects.create(
        company_profile=original.company_profile,
        title=f'{original.title} (копия)'[:200],
        city=original.city,
        direction=original.direction,
        language=original.language,
        minimum_course=original.minimum_course,
        entry_level=original.entry_level,
        salary=original.salary,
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
    if original.practice_available:
        PracticeReview.objects.create(
            internship=copy,
            documents_available=original.practice_documents,
        )
    messages.success(request, 'Создан черновик-копия стажировки. Отредактируйте и опубликуйте его.')
    return redirect('edit_internship', internship_id=copy.pk)


@login_required(login_url='login')
@require_POST
def set_internship_publication(request, internship_id):
    if request.user.role != 'employer':
        return redirect('home')
    internship = get_object_or_404(Internship, pk=internship_id, company_profile__user=request.user)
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
        company_profile__user=request.user,
    )
    if request.method == 'POST':
        internship.delete()
        messages.success(request, 'Стажировка удалена.')
    return redirect('my_internships')
