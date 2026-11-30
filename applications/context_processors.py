from .models import Application, Notification


def notifications_count(request):
    if request.user.is_authenticated:
        count = Notification.objects.filter(
            user=request.user,
            is_read=False
        ).count()
        employer_apps_count = (
            Application.objects.filter(
                internship__company_profile__user=request.user,
                is_viewed_by_employer=False,
            ).count()
            if request.user.role == 'employer'
            else 0
        )
    else:
        count = 0
        employer_apps_count = 0
    return {
        'unread_notifications_count': count,
        'unread_employer_applications_count': employer_apps_count,
    }