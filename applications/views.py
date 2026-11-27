
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
from internships.models import Internship
from users.models import Resume
from .models import Application, Notification

@login_required(login_url='login')
def apply_internship(request, internship_id):
    if request.user.role != 'applicant':
        return redirect('home')
    if request.method != 'POST':
        return redirect('home')
    internship = get_object_or_404(Internship, id=internship_id)
    if not internship.is_published:
        messages.info(request, 'Приём откликов на эту стажировку завершён.')
        return redirect('home')
    if not Resume.objects.filter(user=request.user).exists():
        messages.warning(
            request,
            'Сначала заполните резюме, чтобы откликнуться на стажировку.'
        )
        return redirect('resume')
    application, created = Application.objects.get_or_create(
        applicant=request.user,
        internship=internship
    )
    if created:
        Notification.objects.create(
            user=internship.employer,
            message=f'Новый отклик на стажировку «{internship.title}» от {request.user.full_name}.',
            link='/applications/employer/'
        )
        messages.success(request,'Вы успешно откликнулись на стажировку!')
    else:
        messages.info(request,'Вы уже откликались на эту стажировку.')
    return redirect('home')

@login_required(login_url='login')
def my_applications(request):
    applications = Application.objects.filter(
        applicant=request.user
    ).select_related('internship')
    return render(
        request,
        'applications/my_applications.html',
        {'applications': applications}
    )

@login_required(login_url='login')
def employer_applications(request, internship_id=None):
    if request.user.role != 'employer':
        return redirect('home')
    applications = Application.objects.filter(
        internship__employer=request.user
    ).select_related(
        'applicant',
        'internship',
        'applicant__resume'
    )
    internship = None
    if internship_id is not None:
        internship = get_object_or_404(Internship, pk=internship_id, employer=request.user)
        applications = applications.filter(internship=internship)
    return render(
        request,
        'applications/employer_applications.html',
        {'applications': applications, 'internship': internship},
    )

@login_required(login_url='login')
def update_application_status(request, application_id):
    if request.user.role != 'employer':
        return redirect('home')
    if request.method != 'POST':
        return redirect('employer_applications')
    application = get_object_or_404(
        Application,
        id=application_id,
        internship__employer=request.user
    )
    new_status = request.POST.get('status')
    allowed_statuses = dict(Application.STATUS_CHOICES)
    if new_status in allowed_statuses:
        old_status = application.status
        if old_status != new_status:
            application.status = new_status
            application.save(update_fields=['status'])
            Notification.objects.create(
                user=application.applicant,
                message=(
                    f'Статус вашего отклика на стажировку '
                    f'«{application.internship.title}» изменён: '
                    f'{application.get_status_display()}.'),
                link='/applications/my/')
            messages.success(request, 'Статус отклика обновлён.')
    if request.POST.get('from_internship') == '1':
        return redirect('internship_applications', internship_id=application.internship_id)
    return redirect('employer_applications')

@login_required(login_url='login')
@require_GET
@never_cache
def my_notifications(request):
    if request.headers.get('X-Requested-With') != 'XMLHttpRequest':
        return redirect(reverse('profile', query={'notifications': '1'}))

    notifications = request.user.notifications.order_by('-created_at', '-pk')
    page = Paginator(notifications, 20).get_page(request.GET.get('page'))
    for notification in page:
        if not url_has_allowed_host_and_scheme(
            notification.link, {request.get_host()}, require_https=request.is_secure()
        ):
            notification.link = ''
    return render(
        request,
        'applications/notifications.html',
        {'notifications': page},
    )

@login_required(login_url='login')
@require_POST
def read_notification(request, notification_id):
    notification = get_object_or_404(request.user.notifications, pk=notification_id)
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=['is_read'])
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'unread_count': request.user.notifications.filter(is_read=False).count()})
    return redirect('my_notifications')
