"""JSON API для статического фронтенда (GitHub Pages) и мобильных/внешних клиентов."""

from __future__ import annotations

import json
from urllib.parse import urlparse

from django.contrib.auth import authenticate
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Case, F, IntegerField, Q, Value, When
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from applications.models import Application, Notification
from users.models import AuthToken, CollegeProfile, User, sync_skills

from .forms import InternshipForm
from .models import Internship, ParseRun, PracticeReview, SavedInternship
from .parsers import KNOWN_SOURCES, run_parsers
from .parsers.runner import SOURCE_NAMES
from .specialties import (
    DEPARTMENT_CHOICES,
    SPECIALTY_CHOICES,
    SPECIALTY_GROUPS,
)
from .views import _is_approved_college, filter_catalog_cities, filter_catalog_text


def _json_body(request) -> dict:
    if not request.body:
        return {}
    try:
        data = json.loads(request.body.decode('utf-8'))
        return data if isinstance(data, dict) else {}
    except (ValueError, UnicodeDecodeError):
        return {}


def _get_token_key(request) -> str:
    auth_header = request.headers.get('Authorization', '').strip()
    if auth_header.lower().startswith('bearer '):
        return auth_header[7:].strip()
    return ''


def _get_api_user(request) -> User | None:
    key = _get_token_key(request)
    if not key:
        return None
    token = AuthToken.objects.select_related('user').filter(key=key).first()
    if token and token.user.is_active:
        return token.user
    return None


def _serialize_user(user: User) -> dict:
    college_status = None
    college_name = ''
    if user.role == 'college':
        cp = CollegeProfile.objects.filter(user=user).first()
        if cp:
            college_status = cp.status
            college_name = cp.college_name
    return {
        'id': user.id,
        'email': user.email or user.username,
        'full_name': user.full_name,
        'role': user.role,
        'role_display': user.get_role_display(),
        'preferred_specialty': user.preferred_specialty,
        'preferred_specialty_display': user.get_preferred_specialty_display() if user.preferred_specialty else '',
        'is_superuser': user.is_superuser,
        'college_status': college_status,
        'college_name': college_name,
    }


def _serialize_internship(item: Internship, full: bool = False) -> dict:
    review = item.practice_review_obj
    data = {
        'id': item.id,
        'title': item.title,
        'company_name': item.company_name,
        'specialty': item.specialty,
        'specialty_display': item.get_specialty_display(),
        'department': item.department,
        'department_display': item.get_department_display(),
        'origin': item.origin,
        'origin_display': item.get_origin_display(),
        'source_key': item.source_key,
        'source_name': item.source_name,
        'source_url': item.source_url,
        'has_external_url': item.has_external_url,
        'city': item.city,
        'work_format': item.work_format,
        'work_format_display': item.get_work_format_display() if item.work_format else '',
        'schedule': item.schedule,
        'schedule_display': item.get_schedule_display() if item.schedule else '',
        'duration': item.duration,
        'duration_display': item.get_duration_display() if item.duration else '',
        'minimum_course': item.minimum_course,
        'salary': item.salary,
        'salary_to': item.salary_to,
        'salary_display': item.salary_display,
        'skills': item.skills_list(),
        'requirements': item.requirements,
        'conditions': item.conditions,
        'views_count': item.views_count,
        'clicks_count': item.clicks_count,
        'is_published': item.is_published,
        'practice_available': item.practice_available,
        'practice_status': item.practice_status,
        'practice_status_display': item.get_practice_status_display(),
        'practice_documents': item.practice_documents,
        'practice_comment': item.practice_comment,
        'reviewed_by_college': review.college.college_name if review and review.college else '',
        'deadline': item.deadline.isoformat() if item.deadline else None,
        'spots_count': item.spots_count,
        'created_at': item.created_at.isoformat() if item.created_at else None,
    }
    if full:
        data['published_at'] = item.published_at.isoformat() if item.published_at else None
    return data


@require_GET
def api_health(request):
    return JsonResponse({
        'status': 'ok',
        'internships_count': Internship.objects.filter(is_published=True).count(),
    })


@require_GET
def api_meta(request):
    available_sources = list(
        Internship.objects.filter(is_published=True)
        .values_list('source_key', 'source_name')
        .distinct()
        .order_by('source_name')
    )
    source_map = {k: (v or SOURCE_NAMES.get(k, k)) for k, v in available_sources if k}
    sources = [
        {'value': k, 'label': v}
        for k, v in sorted(source_map.items(), key=lambda x: (x[0] != 'college', x[1]))
    ]
    return JsonResponse({
        'departments': [{'value': v, 'label': l} for v, l in DEPARTMENT_CHOICES],
        'specialties': [{'value': v, 'label': l} for v, l in SPECIALTY_CHOICES],
        'specialty_groups': [
            {
                'label': group_label,
                'items': [{'value': v, 'label': l} for v, l in items],
            }
            for group_label, items in SPECIALTY_GROUPS
        ],
        'cities': [c for c, _ in Internship.CITY_CHOICES],
        'work_formats': [{'value': v, 'label': l} for v, l in Internship.FORMAT_CHOICES],
        'schedules': [{'value': v, 'label': l} for v, l in Internship.SCHEDULE_CHOICES],
        'durations': [{'value': v, 'label': l} for v, l in Internship.DURATION_CHOICES],
        'courses': [{'value': v, 'label': l} for v, l in Internship.COURSE_CHOICES],
        'sources': sources,
        'application_statuses': [{'value': v, 'label': l} for v, l in Application.STATUS_CHOICES],
    })


@require_GET
def api_internships(request):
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

    user = _get_api_user(request)
    saved_ids = []
    applied_ids = []
    if user and user.role == 'applicant':
        saved_ids = list(SavedInternship.objects.filter(user=user).values_list('internship_id', flat=True))
        applied_ids = list(Application.objects.filter(applicant=user).values_list('internship_id', flat=True))

    return JsonResponse({
        'items': [_serialize_internship(item) for item in page_obj.object_list],
        'total_found': paginator.count,
        'page': page_obj.number,
        'num_pages': paginator.num_pages,
        'has_next': page_obj.has_next(),
        'has_previous': page_obj.has_previous(),
        'saved_ids': saved_ids,
        'applied_ids': applied_ids,
    })


@require_GET
def api_internship_detail(request, internship_id):
    internship = get_object_or_404(
        Internship.objects.select_related('practice_review', 'practice_review__college').prefetch_related('skills'),
        pk=internship_id,
    )
    user = _get_api_user(request)
    can_manage = bool(user and _is_approved_college(user))
    if not internship.is_published and not can_manage:
        return JsonResponse({'error': 'Стажировка не найдена.'}, status=404)

    if not can_manage:
        Internship.objects.filter(pk=internship.pk).update(views_count=F('views_count') + 1)
        internship.views_count += 1

    similar = (
        Internship.objects.filter(specialty=internship.specialty, is_published=True)
        .exclude(pk=internship.pk)
        .select_related('practice_review', 'practice_review__college')
        .prefetch_related('skills')
        .order_by('-created_at')[:4]
    )

    is_saved = False
    existing_app = None
    if user and user.role == 'applicant':
        is_saved = SavedInternship.objects.filter(user=user, internship=internship).exists()
        app = Application.objects.filter(applicant=user, internship=internship).first()
        if app:
            existing_app = {
                'id': app.id,
                'status': app.status,
                'status_display': app.get_status_display(),
                'created_at': app.created_at.isoformat(),
            }

    return JsonResponse({
        'item': _serialize_internship(internship, full=True),
        'similar': [_serialize_internship(s) for s in similar],
        'is_saved': is_saved,
        'existing_application': existing_app,
        'can_manage': can_manage,
    })


@csrf_exempt
@require_POST
def api_internship_click(request, internship_id):
    internship = get_object_or_404(Internship, pk=internship_id, is_published=True)
    parsed = urlparse((internship.source_url or '').strip())
    if parsed.scheme not in ('http', 'https') or not parsed.netloc:
        return JsonResponse({'error': 'Внешняя ссылка не указана.'}, status=400)

    Internship.objects.filter(pk=internship.pk).update(clicks_count=F('clicks_count') + 1)
    internship.clicks_count += 1

    user = _get_api_user(request)
    if user and user.role == 'applicant':
        Application.objects.get_or_create(
            applicant=user,
            internship=internship,
            defaults={'status': 'clicked'},
        )

    return JsonResponse({
        'source_url': internship.source_url,
        'clicks_count': internship.clicks_count,
    })


@csrf_exempt
@require_POST
def api_auth_register(request):
    data = _json_body(request)
    email = (data.get('email') or '').strip().lower()
    full_name = (data.get('full_name') or '').strip()
    password = data.get('password') or ''
    role = data.get('role') or 'applicant'

    if role not in ('applicant', 'college'):
        return JsonResponse({'error': 'Некорректная роль.'}, status=400)
    if not email or '@' not in email:
        return JsonResponse({'error': 'Укажите корректную электронную почту.'}, status=400)
    if not full_name:
        return JsonResponse({'error': 'Укажите ФИО.'}, status=400)
    if len(password) < 4:
        return JsonResponse({'error': 'Пароль должен содержать минимум 4 символа.'}, status=400)
    if User.objects.filter(Q(email__iexact=email) | Q(username__iexact=email)).exists():
        return JsonResponse({'error': 'Пользователь с такой почтой уже зарегистрирован.'}, status=400)

    if role == 'college':
        college_name = (data.get('college_name') or '').strip()
        position = (data.get('position') or '').strip()
        contact_phone = (data.get('contact_phone') or '').strip()
        contact_email = (data.get('contact_email') or '').strip()
        if not all((college_name, position, contact_phone, contact_email)):
            return JsonResponse({'error': 'Заполните все поля информации о колледже.'}, status=400)

    with transaction.atomic():
        user = User.objects.create_user(
            username=email,
            email=email,
            password=password,
            full_name=full_name,
            role=role,
        )
        if role == 'college':
            cp = CollegeProfile.objects.create(
                user=user,
                institution_type=data.get('institution_type') or 'college',
                college_name=data['college_name'].strip(),
                position=data['position'].strip(),
                contact_phone=data['contact_phone'].strip(),
                contact_email=data['contact_email'].strip(),
                status='pending',
            )
            admins = User.objects.filter(is_superuser=True)
            Notification.objects.bulk_create([
                Notification(
                    user=admin,
                    message=f'Новая заявка от представителя колледжа: {cp.college_name}. Контактное лицо: {full_name}.',
                    link='/admin/users/collegeprofile/',
                )
                for admin in admins
            ])
        token = AuthToken.issue_for(user)

    return JsonResponse({'token': token.key, 'user': _serialize_user(user)}, status=201)


@csrf_exempt
@require_POST
def api_auth_login(request):
    data = _json_body(request)
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    if not email or not password:
        return JsonResponse({'error': 'Введите почту и пароль.'}, status=400)

    users = User.objects.filter(email__iexact=email)
    if users.count() != 1:
        return JsonResponse({'error': 'Неверная почта или пароль.'}, status=401)
    user = authenticate(username=users.first().username, password=password)
    if user is None:
        return JsonResponse({'error': 'Неверная почта или пароль.'}, status=401)

    token = AuthToken.issue_for(user)
    return JsonResponse({'token': token.key, 'user': _serialize_user(user)})


@csrf_exempt
@require_POST
def api_auth_logout(request):
    key = _get_token_key(request)
    if key:
        AuthToken.objects.filter(key=key).delete()
    return JsonResponse({'ok': True})


@csrf_exempt
@require_http_methods(['GET', 'PATCH'])
def api_auth_me(request):
    user = _get_api_user(request)
    if not user:
        return JsonResponse({'error': 'Требуется авторизация.'}, status=401)

    if request.method == 'PATCH':
        data = _json_body(request)
        specialty = (data.get('preferred_specialty') or '').strip()
        if specialty and specialty not in dict(SPECIALTY_CHOICES):
            return JsonResponse({'error': 'Некорректный код специальности КМПО.'}, status=400)
        if user.role == 'applicant':
            user.preferred_specialty = specialty
            user.save(update_fields=['preferred_specialty'])

    return JsonResponse({'user': _serialize_user(user)})


@require_GET
def api_saved_list(request):
    user = _get_api_user(request)
    if not user:
        return JsonResponse({'error': 'Требуется авторизация.'}, status=401)
    if user.role != 'applicant':
        return JsonResponse({'items': [], 'applied_ids': []})

    saved = SavedInternship.objects.filter(user=user).select_related(
        'internship', 'internship__practice_review', 'internship__practice_review__college'
    ).prefetch_related('internship__skills')
    applied_ids = list(Application.objects.filter(applicant=user).values_list('internship_id', flat=True))
    return JsonResponse({
        'items': [_serialize_internship(s.internship) for s in saved],
        'applied_ids': applied_ids,
    })


@csrf_exempt
@require_POST
def api_saved_toggle(request, internship_id):
    user = _get_api_user(request)
    if not user:
        return JsonResponse({'error': 'Требуется авторизация.'}, status=401)
    if user.role != 'applicant':
        return JsonResponse({'error': 'Доступно только студентам.'}, status=403)

    internship = get_object_or_404(Internship, pk=internship_id, is_published=True)
    saved, created = SavedInternship.objects.get_or_create(user=user, internship=internship)
    if not created:
        saved.delete()
    return JsonResponse({'is_saved': created})


@require_GET
def api_applications_list(request):
    user = _get_api_user(request)
    if not user:
        return JsonResponse({'error': 'Требуется авторизация.'}, status=401)
    if user.role != 'applicant':
        return JsonResponse({'items': []})

    apps = Application.objects.filter(applicant=user).select_related(
        'internship', 'internship__practice_review', 'internship__practice_review__college'
    ).prefetch_related('internship__skills')
    return JsonResponse({
        'items': [
            {
                'id': app.id,
                'status': app.status,
                'status_display': app.get_status_display(),
                'student_note': app.student_note,
                'created_at': app.created_at.isoformat(),
                'internship': _serialize_internship(app.internship),
            }
            for app in apps
        ]
    })


@csrf_exempt
@require_http_methods(['PATCH', 'DELETE'])
def api_application_detail(request, application_id):
    user = _get_api_user(request)
    if not user:
        return JsonResponse({'error': 'Требуется авторизация.'}, status=401)
    app = get_object_or_404(Application, pk=application_id, applicant=user)

    if request.method == 'DELETE':
        app.delete()
        return JsonResponse({'ok': True})

    data = _json_body(request)
    new_status = data.get('status')
    if new_status in dict(Application.STATUS_CHOICES):
        app.status = new_status
    if 'student_note' in data:
        app.student_note = str(data.get('student_note') or '').strip()
    app.save(update_fields=['status', 'student_note', 'updated_at'])
    return JsonResponse({
        'id': app.id,
        'status': app.status,
        'status_display': app.get_status_display(),
        'student_note': app.student_note,
    })


@require_GET
def api_college_dashboard(request):
    user = _get_api_user(request)
    if not user:
        return JsonResponse({'error': 'Требуется авторизация.'}, status=401)
    if not _is_approved_college(user):
        return JsonResponse({'error': 'Кабинет доступен подтверждённому представителю колледжа.'}, status=403)

    tab = request.GET.get('tab', 'college')
    if tab not in ('college', 'parsed', 'practice_approved', 'unpublished'):
        tab = 'college'

    base_qs = Internship.objects.select_related(
        'practice_review', 'practice_review__college', 'added_by'
    ).prefetch_related('skills')

    if tab == 'parsed':
        items_qs = base_qs.filter(origin='parsed', is_published=True)
    elif tab == 'practice_approved':
        items_qs = base_qs.filter(practice_review__status='approved', is_published=True)
    elif tab == 'unpublished':
        items_qs = base_qs.filter(is_published=False)
    else:
        items_qs = base_qs.filter(origin='college', is_published=True)

    runs = [
        {
            'id': r.id,
            'source_key': r.source_key,
            'source_name': r.source_name,
            'status': r.status,
            'status_display': r.get_status_display(),
            'fetched_count': r.fetched_count,
            'saved_count': r.saved_count,
            'updated_count': r.updated_count,
            'filtered_out_count': r.filtered_out_count,
            'started_at': r.started_at.isoformat(),
        }
        for r in ParseRun.objects.all()[:10]
    ]

    cp = CollegeProfile.objects.filter(user=user).first()
    return JsonResponse({
        'tab': tab,
        'college_profile': {
            'college_name': cp.college_name if cp else 'КМПО РАНХиГС',
            'position': cp.position if cp else 'Администратор',
        },
        'counts': {
            'college': base_qs.filter(origin='college', is_published=True).count(),
            'parsed': base_qs.filter(origin='parsed', is_published=True).count(),
            'practice_approved': base_qs.filter(practice_review__status='approved', is_published=True).count(),
            'unpublished': base_qs.filter(is_published=False).count(),
        },
        'items': [_serialize_internship(i) for i in items_qs.order_by('-created_at')[:50]],
        'recent_runs': runs,
        'known_sources': KNOWN_SOURCES,
    })


@csrf_exempt
@require_POST
def api_college_create_internship(request):
    user = _get_api_user(request)
    if not user:
        return JsonResponse({'error': 'Требуется авторизация.'}, status=401)
    if not _is_approved_college(user):
        return JsonResponse({'error': 'Недостаточно прав.'}, status=403)

    data = _json_body(request)
    if not (data.get('source_name') or '').strip():
        data['source_name'] = 'Колледж КМПО'
    form = InternshipForm(data)
    if not form.is_valid():
        return JsonResponse({'error': 'Проверьте заполнение полей.', 'fields': form.errors}, status=400)
    obj = form.save(college_user=user)
    return JsonResponse({'item': _serialize_internship(obj, full=True)}, status=201)


@csrf_exempt
@require_http_methods(['PATCH', 'DELETE'])
def api_college_internship_detail(request, internship_id):
    user = _get_api_user(request)
    if not user:
        return JsonResponse({'error': 'Требуется авторизация.'}, status=401)
    if not _is_approved_college(user):
        return JsonResponse({'error': 'Недостаточно прав.'}, status=403)

    internship = get_object_or_404(Internship, pk=internship_id)
    if request.method == 'DELETE':
        internship.delete()
        return JsonResponse({'ok': True})

    data = _json_body(request)
    if set(data.keys()) == {'is_published'}:
        internship.is_published = bool(data['is_published'])
        internship.save(update_fields=['is_published'])
        return JsonResponse({'item': _serialize_internship(internship, full=True)})

    # Полное редактирование: дополняем отсутствующие поля текущими значениями
    payload = {
        'title': data.get('title', internship.title),
        'company_name': data.get('company_name', internship.company_name),
        'specialty': data.get('specialty', internship.specialty),
        'source_url': data.get('source_url', internship.source_url),
        'source_name': data.get('source_name', internship.source_name),
        'city': data.get('city', internship.city),
        'minimum_course': data.get('minimum_course', internship.minimum_course or ''),
        'salary': data.get('salary', internship.salary if internship.salary is not None else ''),
        'salary_to': data.get('salary_to', internship.salary_to if internship.salary_to is not None else ''),
        'work_format': data.get('work_format', internship.work_format),
        'schedule': data.get('schedule', internship.schedule),
        'duration': data.get('duration', internship.duration),
        'deadline': data.get('deadline', internship.deadline.isoformat() if internship.deadline else ''),
        'spots_count': data.get('spots_count', internship.spots_count or ''),
        'requirements': data.get('requirements', internship.requirements),
        'conditions': data.get('conditions', internship.conditions),
        'skills': data.get('skills', ', '.join(internship.skills_list())),
        'practice_approved': data.get('practice_approved', internship.practice_status == 'approved'),
        'practice_documents': data.get('practice_documents', internship.practice_documents),
    }
    form = InternshipForm(payload, instance=internship)
    if not form.is_valid():
        return JsonResponse({'error': 'Проверьте заполнение полей.', 'fields': form.errors}, status=400)
    obj = form.save(college_user=user)
    if 'is_published' in data:
        obj.is_published = bool(data['is_published'])
        obj.save(update_fields=['is_published'])
    return JsonResponse({'item': _serialize_internship(obj, full=True)})


@csrf_exempt
@require_POST
def api_college_practice(request, internship_id):
    user = _get_api_user(request)
    if not user:
        return JsonResponse({'error': 'Требуется авторизация.'}, status=401)
    if not _is_approved_college(user):
        return JsonResponse({'error': 'Недостаточно прав.'}, status=403)

    internship = get_object_or_404(Internship, pk=internship_id)
    data = _json_body(request)
    new_status = data.get('status')
    if new_status not in ('approved', 'rejected'):
        return JsonResponse({'error': 'Некорректный статус практики.'}, status=400)

    comment = str(data.get('comment') or '').strip()
    college_profile = CollegeProfile.objects.filter(user=user, status='approved').first()
    review, _ = PracticeReview.objects.get_or_create(internship=internship)
    review.status = new_status
    review.comment = comment
    if college_profile:
        review.college = college_profile
    review.save()
    return JsonResponse({'item': _serialize_internship(internship, full=True)})


@csrf_exempt
@require_POST
def api_college_parse(request):
    user = _get_api_user(request)
    if not user:
        return JsonResponse({'error': 'Требуется авторизация.'}, status=401)
    if not _is_approved_college(user):
        return JsonResponse({'error': 'Недостаточно прав.'}, status=403)

    data = _json_body(request)
    source_key = str(data.get('source_key') or '').strip()
    runs = run_parsers(source_keys=[source_key] if source_key else None)
    return JsonResponse({
        'saved': sum(r.saved_count for r in runs),
        'updated': sum(r.updated_count for r in runs),
        'filtered_out': sum(r.filtered_out_count for r in runs),
        'errors': [r.source_name for r in runs if r.status == 'error'],
    })
