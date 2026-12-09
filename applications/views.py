from urllib.parse import urlparse

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import F
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from internships.models import Internship

from .models import Application


def _is_valid_external_url(url: str) -> bool:
    parsed = urlparse((url or '').strip())
    return parsed.scheme in ('http', 'https') and bool(parsed.netloc)


def go_to_source(request, internship_id):
    """Фиксирует переход на сайт-источник и перенаправляет студента на оригинальную вакансию."""
    internship = get_object_or_404(Internship, id=internship_id, is_published=True)
    if not _is_valid_external_url(internship.source_url):
        messages.info(
            request,
            'Для этой стажировки от колледжа не указана внешняя ссылка — уточните детали отклика в описании.',
        )
        return redirect('internship_detail', internship_id=internship.pk)

    Internship.objects.filter(pk=internship.pk).update(clicks_count=F('clicks_count') + 1)

    if request.user.is_authenticated and request.user.role == 'applicant':
        for_practice = (
            request.POST.get('for_practice') in ('1', 'on', 'true')
            if request.method == 'POST'
            else False
        )
        Application.objects.get_or_create(
            applicant=request.user,
            internship=internship,
            defaults={
                'status': 'clicked',
                'for_practice': for_practice,
            },
        )

    return HttpResponseRedirect(internship.source_url)


@login_required(login_url='login')
@require_POST
def update_my_application(request, application_id):
    if request.user.role != 'applicant':
        return redirect('profile')
    application = get_object_or_404(Application, pk=application_id, applicant=request.user)
    new_status = request.POST.get('status', '')
    student_note = request.POST.get('student_note', '').strip()
    if new_status in dict(Application.STATUS_CHOICES):
        application.status = new_status
        application.student_note = student_note
        application.save(update_fields=['status', 'student_note', 'updated_at'])
        messages.success(request, 'Статус отклика обновлён.')
    return redirect('my_applications')


@login_required(login_url='login')
@require_POST
def withdraw_application(request, application_id):
    if request.user.role != 'applicant':
        return redirect('profile')
    application = get_object_or_404(Application, pk=application_id, applicant=request.user)
    title = application.internship.title
    application.delete()
    messages.success(request, f'Запись о стажировке «{title}» удалена из ваших откликов.')
    return redirect('my_applications')


@login_required(login_url='login')
def my_applications(request):
    if request.user.role != 'applicant':
        return redirect('profile')
    applications = Application.objects.filter(
        applicant=request.user,
    ).select_related('internship')
    return render(
        request,
        'applications/my_applications.html',
        {
            'applications': applications,
            'status_choices': Application.STATUS_CHOICES,
        },
    )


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
