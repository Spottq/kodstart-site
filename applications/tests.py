from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from internships.models import Internship

from .models import Application, Notification


class NotificationAndExternalApplyTests(TestCase):
    headers = {'X-Requested-With': 'XMLHttpRequest'}

    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.student = users.create_user(username='student', role='applicant')
        cls.other_student = users.create_user(username='other-student', role='applicant')
        cls.notification = Notification.objects.create(user=cls.student, message='Новая стажировка')
        cls.other_notification = Notification.objects.create(user=cls.other_student, message='Чужое уведомление')

    def setUp(self):
        self.client.force_login(self.student)

    def test_popup_fragment_contains_only_current_users_notifications(self):
        response = self.client.get(reverse('my_notifications'), headers=self.headers)
        self.assertContains(response, self.notification.message)
        self.assertNotContains(response, self.other_notification.message)
        self.assertNotContains(response, '<html')

    def test_mark_read_returns_updated_badge_count(self):
        url = reverse('read_notification', args=[self.notification.pk])
        response = self.client.post(url, headers=self.headers)
        self.assertEqual(response.json(), {'unread_count': 0})
        self.notification.refresh_from_db()
        self.assertTrue(self.notification.is_read)

    def test_go_to_source_tracks_application_and_allows_status_update_and_withdraw(self):
        internship = Internship.objects.create(
            title='Стажёр Python',
            company_name='Код',
            specialty='09.02.07',
            origin='parsed',
            source_key='habr',
            source_name='Хабр Карьера',
            source_url='https://career.habr.com/vacancies/999',
        )
        response = self.client.get(reverse('go_to_source', args=[internship.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], internship.source_url)

        app = Application.objects.get(applicant=self.student, internship=internship)
        self.assertEqual(app.status, 'clicked')

        self.client.post(
            reverse('update_my_application', args=[app.pk]),
            {'status': 'applied', 'student_note': 'Отправил отклик на сайте'},
        )
        app.refresh_from_db()
        self.assertEqual(app.status, 'applied')
        self.assertEqual(app.student_note, 'Отправил отклик на сайте')

        self.client.post(reverse('withdraw_application', args=[app.pk]))
        self.assertFalse(Application.objects.filter(pk=app.pk).exists())
