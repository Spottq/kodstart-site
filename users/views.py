from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from .models import Resume, CollegeProfile, CompanyProfile, User
from .forms import ResumeForm, RegisterForm, EmailLoginForm, CompanyProfileForm
from internships.models import Internship, PracticeReview
from applications.models import Notification

def register(request):
    role = request.GET.get('role', 'applicant')
    if role not in dict(User.ROLE_CHOICES):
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
                            link='/admin/users/collegeprofile/'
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
    if role not in dict(User.ROLE_CHOICES):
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
            if form.user.role == 'employer':
                return redirect('my_internships')
            if form.user.role == 'college':
                return redirect('college_dashboard')
            return redirect('profile')
    else:
        form = EmailLoginForm()
    return render(request, 'users/login.html', {'form': form, 'role': role, 'next_url': next_url})

@login_required(login_url='login')
def profile(request):
    return render(request, 'users/profile.html')

def user_logout(request):
    if request.method == 'POST':
        logout(request)
    return redirect('login')

@login_required(login_url='login')
def resume(request):
    if request.user.role != 'applicant':
        return redirect('profile')
    existing_resume = Resume.objects.filter(user=request.user).first()
    is_editing = request.method == 'POST' or request.GET.get('edit') == '1' or existing_resume is None
    if request.method == 'POST':
        form = ResumeForm(request.POST, instance=existing_resume)
        if form.is_valid():
            resume_obj = form.save(commit=False)
            resume_obj.user = request.user
            resume_obj.save()
            messages.success(request, 'Резюме сохранено.')
            return redirect('resume')
    else:
        form = ResumeForm(instance=existing_resume)
    return render(
        request,
        'users/resume.html',
        {
            'form': form,
            'resume': existing_resume,
            'is_editing': is_editing,
        }
    )

@login_required(login_url='login')
def company_profile(request):
    if request.user.role != 'employer':
        return redirect('profile')
    company = CompanyProfile.objects.filter(user=request.user).first()
    if request.method == 'POST':
        form = CompanyProfileForm(request.POST, instance=company)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.user = request.user
            obj.save()
            messages.success(request, 'Профиль компании сохранён.')
            return redirect('company_profile')
    else:
        form = CompanyProfileForm(instance=company)
    return render(
        request,
        'users/company_profile.html',
        {'form': form, 'company': company},
    )


@login_required(login_url='login')
def employer_candidates(request):
    if request.user.role != 'employer':
        return redirect('home')
    resumes = Resume.objects.select_related('user').prefetch_related('skills').order_by('-updated_at')
    query = request.GET.get('q', '').strip()
    education_level = request.GET.get('education_level', '')
    if education_level not in dict(Resume.EDUCATION_LEVEL_CHOICES):
        education_level = ''
    course = request.GET.get('course', '')
    if course not in {str(c) for c, _ in Internship.COURSE_CHOICES}:
        course = ''
    city = request.GET.get('city', '').strip()
    practice_only = request.GET.get('practice') == '1'

    if query:
        resumes = resumes.filter(
            Q(user__full_name__icontains=query)
            | Q(education__icontains=query)
            | Q(specialty__icontains=query)
            | Q(direction__icontains=query)
            | Q(skills__name__icontains=query)
        ).distinct()
    if education_level:
        resumes = resumes.filter(education_level=education_level)
    if course:
        resumes = resumes.filter(course=int(course))
    if city:
        resumes = resumes.filter(city__icontains=city)
    if practice_only:
        resumes = resumes.filter(looking_for_practice=True)

    employer_internships = Internship.objects.filter(
        company_profile__user=request.user, is_published=True
    ).order_by('-created_at')
    return render(
        request,
        'users/employer_candidates.html',
        {
            'resumes': resumes,
            'employer_internships': employer_internships,
            'selected_query': query,
            'selected_education_level': education_level,
            'selected_course': course,
            'selected_city': city,
            'practice_only': practice_only,
            'education_level_choices': Resume.EDUCATION_LEVEL_CHOICES,
            'course_choices': Internship.COURSE_CHOICES,
        },
    )


@login_required(login_url='login')
@require_POST
def invite_candidate(request, student_id):
    if request.user.role != 'employer':
        return redirect('home')
    student = get_object_or_404(User, pk=student_id, role='applicant')
    internship_id = request.POST.get('internship_id')
    internship = get_object_or_404(Internship, pk=internship_id, company_profile__user=request.user)
    note = request.POST.get('message', '').strip()
    text = f'Компания «{internship.company}» приглашает вас на стажировку «{internship.title}».'
    if note:
        text += f' Сообщение: {note}'
    Notification.objects.create(
        user=student,
        message=text,
        link=reverse('internship_detail', args=[internship.id]),
    )
    messages.success(
        request,
        f'Приглашение отправлено кандидату {student.full_name or student.username}.',
    )
    return redirect('employer_candidates')


@login_required(login_url='login')
def college_dashboard(request):
    if request.user.role != 'college':
        return redirect('profile')
    college_profile = CollegeProfile.objects.filter(user=request.user).first()
    if not college_profile or college_profile.status != 'approved':
        return redirect('college_waiting')
    tab = request.GET.get('tab', 'pending')
    if tab not in ('pending', 'approved', 'rejected'):
        tab = 'pending'
    base_qs = Internship.objects.filter(practice_review__isnull=False).select_related(
        'company_profile', 'practice_review', 'practice_review__college'
    )
    internships = base_qs.filter(practice_review__status=tab).order_by('-created_at')
    return render(
        request,
        'users/college_dashboard.html',
        {
            'college_profile': college_profile,
            'internships': internships,
            'current_tab': tab,
            'pending_count': base_qs.filter(practice_review__status='pending').count(),
            'approved_count': base_qs.filter(practice_review__status='approved').count(),
            'rejected_count': base_qs.filter(practice_review__status='rejected').count(),
        }
    )

@login_required(login_url='login')
def update_practice_status(request, internship_id):
    if request.user.role != 'college':
        return redirect('profile')

    college_profile = CollegeProfile.objects.filter(
        user=request.user,
        status='approved'
    ).first()
    if not college_profile:
        return redirect('college_waiting')
    if request.method != 'POST':
        return redirect('college_dashboard')
    internship = get_object_or_404(
        Internship.objects.select_related('company_profile', 'practice_review'),
        id=internship_id,
        practice_review__isnull=False,
    )
    review = internship.practice_review
    new_status = request.POST.get('status')
    if new_status not in ['approved', 'rejected']:
        messages.error(request, 'Некорректный статус.')
        return redirect('college_dashboard')
    comment = request.POST.get('comment', '').strip()
    if review.status == new_status and review.comment == comment:
        messages.info(request, 'Статус практики уже установлен.')
        return redirect('college_dashboard')
    review.status = new_status
    review.comment = comment
    review.college = college_profile
    review.save(update_fields=['status', 'comment', 'college', 'updated_at'])
    status_text = (
        'подтверждена как подходящая для производственной практики'
        if new_status == 'approved'
        else 'отклонена при проверке производственной практики'
    )
    notification_text = (
        f'Стажировка «{internship.title}» {status_text} '
        f'учебным заведением «{college_profile.college_name}».'
    )
    if comment:
        notification_text += f' Комментарий: {comment}'
    Notification.objects.create(
        user=internship.employer,
        message=notification_text,
        link=reverse('my_internships'),
    )
    messages.success(request, 'Статус стажировки успешно изменён.')
    next_tab = request.POST.get('tab', 'pending')
    if next_tab not in ('pending', 'approved', 'rejected'):
        next_tab = 'pending'
    return redirect(reverse('college_dashboard', query={'tab': next_tab}))
