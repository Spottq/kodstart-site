from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from applications.models import Notification
from internships.models import Internship, ParseRun, PracticeReview
from internships.parsers import KNOWN_SOURCES, run_parsers

from .forms import EmailLoginForm, RegisterForm, StudentSpecialtyForm
from .models import CollegeProfile


def _get_approved_college(user):
    if not user.is_authenticated or user.role != 'college':
        return None
    return CollegeProfile.objects.filter(user=user, status='approved').first()


def register(request):
    role = request.GET.get('role', 'applicant')
    if role not in dict(request.user.__class__.ROLE_CHOICES if hasattr(request.user, 'ROLE_CHOICES') else [('applicant', ''), ('college', '')]):
        role = 'applicant'
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                user = form.save()
                if user.role == 'college':
                    college_profile = form.save_college_profile(user)
                    admins = user.__class__.objects.filter(is_superuser=True)
                    contact_name = user.full_name or user.username
                    Notification.objects.bulk_create([
                        Notification(
                            user=admin,
                            message=(
                                f'Новая заявка от представителя колледжа: '
                                f'{college_profile.college_name}. '
                                f'Контактное лицо: {contact_name}.'
                            ),
                            link='/admin/users/collegeprofile/',
                        )
                        for admin in admins
                    ])
            if user.role == 'college':
                return redirect('college_waiting')
            return redirect(reverse('login', query={'role': user.role}))
    else:
        form = RegisterForm(initial={'role': role})
    return render(request, 'users/register.html', {'form': form})


def college_waiting(request):
    college_profile = None
    if request.user.is_authenticated and request.user.role == 'college':
        college_profile = CollegeProfile.objects.filter(user=request.user).first()
        if college_profile and college_profile.status == 'approved':
            return redirect('college_dashboard')
    return render(request, 'users/college_waiting.html', {'college_profile': college_profile})


def user_login(request):
    role = request.GET.get('role', 'applicant')
    if role not in ('applicant', 'college'):
        role = 'applicant'
    next_url = request.POST.get('next', request.GET.get('next', ''))
    if not url_has_allowed_host_and_scheme(next_url, {request.get_host()}, require_https=request.is_secure()):
        next_url = ''
    if request.method == 'POST':
        form = EmailLoginForm(request.POST)
        if form.is_valid():
            login(request, form.user)
            if next_url:
                return redirect(next_url)
            if form.user.role == 'college':
                return redirect('college_dashboard')
            return redirect('profile')
    else:
        form = EmailLoginForm()
    return render(request, 'users/login.html', {'form': form, 'role': role, 'next_url': next_url})


@login_required(login_url='login')
def profile(request):
    specialty_form = None
    if request.user.role == 'applicant':
        if request.method == 'POST':
            specialty_form = StudentSpecialtyForm(request.POST, instance=request.user)
            if specialty_form.is_valid():
                specialty_form.save()
                messages.success(request, 'Специальность сохранена.')
                return redirect('profile')
        else:
            specialty_form = StudentSpecialtyForm(instance=request.user)
    return render(request, 'users/profile.html', {'specialty_form': specialty_form})


def user_logout(request):
    if request.method == 'POST':
        logout(request)
    return redirect('login')


@login_required(login_url='login')
def college_dashboard(request):
    if request.user.role != 'college':
        return redirect('profile')
    college_profile = _get_approved_college(request.user)
    if not college_profile:
        return redirect('college_waiting')

    tab = request.GET.get('tab', 'college')
    if tab not in ('college', 'parsed', 'practice_approved', 'unpublished'):
        tab = 'college'

    base_qs = Internship.objects.select_related(
        'practice_review', 'practice_review__college', 'added_by'
    ).prefetch_related('skills')

    if tab == 'parsed':
        internships = base_qs.filter(origin='parsed', is_published=True)
    elif tab == 'practice_approved':
        internships = base_qs.filter(practice_review__status='approved', is_published=True)
    elif tab == 'unpublished':
        internships = base_qs.filter(is_published=False)
    else:
        internships = base_qs.filter(origin='college', is_published=True)

    internships = internships.order_by('-created_at')[:50]
    recent_runs = ParseRun.objects.all()[:10]

    return render(
        request,
        'users/college_dashboard.html',
        {
            'college_profile': college_profile,
            'internships': internships,
            'current_tab': tab,
            'college_count': base_qs.filter(origin='college', is_published=True).count(),
            'parsed_count': base_qs.filter(origin='parsed', is_published=True).count(),
            'practice_approved_count': base_qs.filter(practice_review__status='approved', is_published=True).count(),
            'unpublished_count': base_qs.filter(is_published=False).count(),
            'recent_runs': recent_runs,
            'known_sources': KNOWN_SOURCES,
        },
    )


@login_required(login_url='login')
@require_POST
def trigger_parse(request):
    if request.user.role != 'college' and not request.user.is_superuser:
        return redirect('profile')
    if request.user.role == 'college' and not _get_approved_college(request.user):
        return redirect('college_waiting')

    source_key = request.POST.get('source_key', '').strip()
    runs = run_parsers(source_keys=[source_key] if source_key else None)
    saved = sum(r.saved_count for r in runs)
    updated = sum(r.updated_count for r in runs)
    filtered = sum(r.filtered_out_count for r in runs)
    errors = [r.source_name for r in runs if r.status == 'error']

    msg = f'Автопарсинг завершён: новых {saved}, обновлено {updated}, отсеяно лишних {filtered}.'
    if errors:
        msg += f' Ошибки источников: {", ".join(errors)}.'
        messages.warning(request, msg)
    else:
        messages.success(request, msg)
    return redirect(reverse('college_dashboard', query={'tab': 'parsed'}))


@login_required(login_url='login')
@require_POST
def update_practice_status(request, internship_id):
    if request.user.role != 'college':
        return redirect('profile')
    college_profile = _get_approved_college(request.user)
    if not college_profile:
        return redirect('college_waiting')

    internship = get_object_or_404(Internship, id=internship_id)
    new_status = request.POST.get('status')
    if new_status not in ('approved', 'rejected'):
        messages.error(request, 'Некорректный статус.')
        return redirect('college_dashboard')

    comment = request.POST.get('comment', '').strip()
    review, _ = PracticeReview.objects.get_or_create(internship=internship)
    review.status = new_status
    review.comment = comment
    review.college = college_profile
    review.save(update_fields=['status', 'comment', 'college', 'updated_at'])

    messages.success(request, 'Статус практики для стажировки обновлён.')
    next_tab = request.POST.get('tab', 'college')
    if next_tab not in ('college', 'parsed', 'practice_approved', 'unpublished'):
        next_tab = 'college'
    return redirect(reverse('college_dashboard', query={'tab': next_tab}))
