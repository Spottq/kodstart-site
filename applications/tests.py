from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from internships.models import Internship
from users.models import CompanyProfile, Resume

from .models import Notification


class NotificationPopupTests(TestCase):
    headers = {'X-Requested-With': 'XMLHttpRequest'}

    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.student = users.create_user(username='student')
        cls.other_student = users.create_user(username='other-student')
        cls.notification = Notification.objects.create(user=cls.student, message='Ваш отклик принят')
        cls.other_notification = Notification.objects.create(user=cls.other_student, message='Чужое уведомление')

    def setUp(self):
        self.client.force_login(self.student)

    def test_popup_fragment_contains_only_current_users_notifications(self):
        response = self.client.get(reverse('my_notifications'), headers=self.headers)

        self.assertContains(response, self.notification.message)
        self.assertNotContains(response, self.other_notification.message)
        self.assertNotContains(response, '<html')

    def test_old_notification_url_redirects_to_the_popup(self):
        self.assertRedirects(
            self.client.get(reverse('my_notifications')),
            reverse('profile', query={'notifications': '1'}),
            fetch_redirect_response=False,
        )

    def test_mark_read_returns_updated_badge_count(self):
        url = reverse('read_notification', args=[self.notification.pk])
        response = self.client.post(url, headers=self.headers)

        self.assertEqual(response.json(), {'unread_count': 0})
        self.notification.refresh_from_db()
        self.assertTrue(self.notification.is_read)

    def test_another_users_notification_cannot_be_marked_read(self):
        url = reverse('read_notification', args=[self.other_notification.pk])
        response = self.client.post(url, headers=self.headers)

        self.assertEqual(response.status_code, 404)
        self.other_notification.refresh_from_db()
        self.assertFalse(self.other_notification.is_read)

    def test_non_applicant_is_redirected_from_my_applications(self):
        employer = get_user_model().objects.create_user(username='emp-app', role='employer')
        self.client.force_login(employer)
        self.assertRedirects(self.client.get(reverse('my_applications')), reverse('profile'))

    def test_apply_notifies_employer_with_internship_applications_link(self):
        employer = get_user_model().objects.create_user(username='emp-notify', role='employer')
        company = CompanyProfile.objects.create(user=employer, name='Код')
        internship = Internship.objects.create(
            title='Стажёр Python',
            company_profile=company,
            direction='backend',
            salary=50000,
            schedule='flexible',
            duration='3_months',
            work_format='remote',
            requirements='Python',
            conditions='Удалённо',
        )
        Resume.objects.create(user=self.student, education='ВУЗ')
        self.client.post(reverse('apply_internship', args=[internship.pk]))
        notif = Notification.objects.get(user=employer)
        self.assertEqual(notif.link, reverse('internship_applications', args=[internship.pk]))
        self.assertIn(self.student.username, notif.message)
