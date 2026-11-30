from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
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
    next_url = request.POST.get('next', '')
    if not url_has_allowed_host_and_scheme(
        next_url, {request.get_host()}, require_https=request.is_secure()
    ):
        next_url = ''
    redirect_target = next_url or 'home'

    internship = get_object_or_404(Internship, id=internship_id)
    if not internship.is_published:
        messages.info(request, 'Приём откликов на эту стажировку завершён.')
        return redirect(redirect_target)
    if not Resume.objects.filter(user=request.user).exists():
        messages.warning(
            request,
            'Сначала заполните резюме, чтобы откликнуться на стажировку.'
        )
        return redirect('resume')
    cover_letter = request.POST.get('cover_letter', '').strip()
    for_practice = request.POST.get('for_practice') in ('1', 'on', 'true')
    application, created = Application.objects.get_or_create(
        applicant=request.user,
        internship=internship,
        defaults={
            'cover_letter': cover_letter,
            'for_practice': for_practice,
        },
    )
    if created:
        applicant_name = request.user.full_name or request.user.username
        Notification.objects.create(
            user=internship.employer,
            message=f'Новый отклик на стажировку «{internship.title}» от {applicant_name}.',
            link=reverse('internship_applications', args=[internship.id]),
        )
        messages.success(request, 'Вы успешно откликнулись на стажировку!')
    else:
        messages.info(request, 'Вы уже откликались на эту стажировку.')
    return redirect(redirect_target)


@login_required(login_url='login')
@require_POST
def withdraw_application(request, application_id):
    if request.user.role != 'applicant':
        return redirect('profile')
    application = get_object_or_404(Application, pk=application_id, applicant=request.user)
    if application.status not in ('pending', 'test_task', 'interview'):
        messages.info(request, 'Нельзя отозвать отклик с финальным статусом.')
        return redirect('my_applications')
    title = application.internship.title
    employer = application.internship.employer
    applicant_name = request.user.full_name or request.user.username
    application.delete()
    Notification.objects.create(
        user=employer,
        message=f'Кандидат {applicant_name} отозвал отклик на стажировку «{title}».',
        link=reverse('employer_applications'),
    )
    messages.success(request, f'Отклик на стажировку «{title}» отозван.')
    return redirect('my_applications')


@login_required(login_url='login')
def my_applications(request):
    if request.user.role != 'applicant':
        return redirect('profile')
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
    base_qs = Application.objects.filter(
        internship__company_profile__user=request.user
    ).select_related(
        'applicant',
        'internship',
        'internship__company_profile',
        'applicant__resume'
    )
    internship = None
    if internship_id is not None:
        internship = get_object_or_404(Internship, pk=internship_id, company_profile__user=request.user)
        base_qs = base_qs.filter(internship=internship)

    counts_raw = dict(base_qs.values_list('status').annotate(total=Count('id')))
    status_tabs = [
        ('all', 'Все', sum(counts_raw.values())),
        *[
            (value, label, counts_raw.get(value, 0))
            for value, label in Application.STATUS_CHOICES
        ],
    ]

    selected_status = request.GET.get('status', 'all')
    if selected_status != 'all' and selected_status not in dict(Application.STATUS_CHOICES):
        selected_status = 'all'
    query = request.GET.get('q', '').strip()
    course = request.GET.get('course', '')
    if course not in {str(c) for c, _ in Internship.COURSE_CHOICES}:
        course = ''
    for_practice_only = request.GET.get('for_practice') == '1'

    applications = base_qs
    if selected_status != 'all':
        applications = applications.filter(status=selected_status)
    if query:
        applications = applications.filter(
            Q(applicant__full_name__icontains=query)
            | Q(applicant__email__icontains=query)
            | Q(applicant__resume__education__icontains=query)
            | Q(applicant__resume__skills__name__icontains=query)
            | Q(internship__title__icontains=query)
        ).distinct()
    if course:
        applications = applications.filter(applicant__resume__course=int(course))
    if for_practice_only:
        applications = applications.filter(for_practice=True)

    app_list = list(applications)
    new_application_ids = {app.id for app in app_list if not app.is_viewed_by_employer}
    if new_application_ids:
        Application.objects.filter(id__in=new_application_ids).update(is_viewed_by_employer=True)

    return render(
        request,
        'applications/employer_applications.html',
        {
            'applications': app_list,
            'new_application_ids': new_application_ids,
            'internship': internship,
            'status_tabs': status_tabs,
            'selected_status': selected_status,
            'selected_query': query,
            'selected_course': course,
            'for_practice_only': for_practice_only,
            'course_choices': Internship.COURSE_CHOICES,
        },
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
        internship__company_profile__user=request.user
    )
    new_status = request.POST.get('status')
    feedback = request.POST.get('employer_feedback', '').strip()
    notes = request.POST.get('employer_notes', '').strip()
    allowed_statuses = dict(Application.STATUS_CHOICES)
    if new_status not in allowed_statuses:
        messages.error(request, 'Некорректный статус отклика.')
    else:
        old_status = application.status
        old_feedback = application.employer_feedback
        changed_status = old_status != new_status
        changed_feedback = feedback != old_feedback
        application.status = new_status
        application.employer_feedback = feedback
        application.employer_notes = notes
        application.is_viewed_by_employer = True
        application.save(
            update_fields=['status', 'employer_feedback', 'employer_notes', 'is_viewed_by_employer', 'updated_at']
        )
        if changed_status or (changed_feedback and feedback):
            msg = (
                f'Статус вашего отклика на стажировку '
                f'«{application.internship.title}» изменён: '
                f'{application.get_status_display()}.'
            )
            if feedback:
                msg += f' Комментарий работодателя: {feedback}'
            Notification.objects.create(
                user=application.applicant,
                message=msg,
                link=reverse('my_applications'),
            )
            messages.success(request, 'Отклик обновлён, кандидату отправлено уведомление.')
        else:
            messages.info(request, 'Изменения сохранены.')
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
