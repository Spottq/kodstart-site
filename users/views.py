from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from .models import Resume, CollegeProfile, User
from .forms import ResumeForm, RegisterForm, EmailLoginForm
from internships.models import Internship
from applications.models import Notification

def register(request):
    role = request.GET.get('role', 'applicant')
    if role not in dict(User.ROLE_CHOICES):
        role = 'applicant'
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            if user.role == 'college':
                college_profile = form.save_college_profile(user)
                admins = user.__class__.objects.filter(is_superuser=True)
                for admin in admins:
                    Notification.objects.create(
                        user=admin,
                        message=(
                            f'Новая заявка от представителя колледжа: '
                            f'{college_profile.college_name}. '
                            f'Контактное лицо: {user.full_name}.'
                        ),
                        link='/admin/users/collegeprofile/'
                    )
                return redirect('college_waiting')
            return redirect(reverse('login', query={'role': user.role}))
    else:
        form = RegisterForm(initial={'role': role})
    return render(request, 'users/register.html', {'form': form})

def college_waiting(request):
    return render(request, 'users/college_waiting.html')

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
            return redirect('my_internships' if form.user.role == 'employer' else 'profile')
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
def college_dashboard(request):
    if request.user.role != 'college':
        return redirect('profile')
    college_profile = CollegeProfile.objects.filter(user=request.user).first()
    if not college_profile or college_profile.status != 'approved':
        return redirect('college_waiting')
    internships = Internship.objects.filter(
        practice_status='pending',
        practice_available=True
    ).order_by('-created_at')
    return render(
        request,
        'users/college_dashboard.html',
        {
            'college_profile': college_profile,
            'internships': internships,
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
        Internship,
        id=internship_id,
        practice_available=True,
        practice_status='pending'
    )
    new_status = request.POST.get('status')
    if new_status not in ['approved', 'rejected']:
        messages.error(request, 'Некорректный статус.')
        return redirect('college_dashboard')
    internship.practice_status = new_status
    internship.save(update_fields=['practice_status'])
    messages.success(request, 'Статус стажировки успешно изменён.')
    return redirect('college_dashboard')
