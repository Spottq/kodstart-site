from django.conf import settings
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.test import TestCase, override_settings
from django.urls import reverse

from internships.models import Internship

from .forms import RegisterForm
from .models import CollegeProfile


@override_settings(STORAGES={
    **settings.STORAGES,
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class AccountEntryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = 'CatalogTesting2026!'
        get_user_model().objects.create_user(
            username='applicant',
            email='applicant@example.com',
            password=cls.password,
            role='applicant',
        )
        college_user = get_user_model().objects.create_user(
            username='college',
            email='college@example.com',
            password=cls.password,
            role='college',
        )
        CollegeProfile.objects.create(
            user=college_user,
            college_name='КМПО РАНХиГС',
            position='Куратор практики',
            contact_phone='+79990000000',
            contact_email='practice@kmpo.ru',
            status='approved',
        )

    def test_login_redirects_according_to_account_role(self):
        for role, selected_role, destination in (
            ('applicant', 'college', 'profile'),
            ('college', 'applicant', 'college_dashboard'),
        ):
            with self.subTest(role=role):
                response = self.client.post(reverse('login', query={'role': selected_role}), {
                    'email': f'{role}@example.com',
                    'password': self.password,
                })
                self.assertRedirects(response, reverse(destination))
                self.client.logout()

    def test_employer_role_is_removed_from_registration_and_login(self):
        login_page = self.client.get(reverse('login'))
        self.assertNotContains(login_page, 'Работодатель')
        reg_form = RegisterForm()
        self.assertEqual([code for code, _ in reg_form.fields['role'].choices], ['applicant', 'college'])

    def test_student_can_save_preferred_specialty_in_profile(self):
        applicant = get_user_model().objects.get(username='applicant')
        self.client.force_login(applicant)
        response = self.client.post(reverse('profile'), {'preferred_specialty': '09.02.07'})
        self.assertRedirects(response, reverse('profile'))
        applicant.refresh_from_db()
        self.assertEqual(applicant.preferred_specialty, '09.02.07')

    def test_switching_away_from_college_ignores_stale_college_fields(self):
        form = RegisterForm({
            'full_name': 'Студент КМПО',
            'email': 'student-switch@example.com',
            'password1': self.password,
            'password2': self.password,
            'role': 'applicant',
            'contact_email': 'not-an-email',
        })
        self.assertTrue(form.is_valid(), form.errors)

    def test_college_waiting_reflects_status_and_redirects_when_approved(self):
        college_user = get_user_model().objects.create_user(
            username='college-wait',
            email='college-wait@example.com',
            password=self.password,
            role='college',
        )
        profile = CollegeProfile.objects.create(
            user=college_user,
            college_name='КМПО РАНХиГС',
            position='Методист',
            contact_phone='+79990000000',
            contact_email='practice@college.ru',
            status='rejected',
        )
        self.client.force_login(college_user)
        rejected_response = self.client.get(reverse('college_waiting'))
        self.assertContains(rejected_response, 'Заявка отклонена')

        profile.status = 'approved'
        profile.save(update_fields=['status'])
        self.assertRedirects(self.client.get(reverse('college_waiting')), reverse('college_dashboard'))

    def test_college_can_update_practice_status_for_parsed_internship(self):
        college_user = get_user_model().objects.get(username='college')
        internship = Internship.objects.create(
            title='Стажёр 1С',
            company_name='Техно',
            specialty='09.02.12',
            origin='parsed',
            source_key='hh',
            source_name='hh.ru',
            source_url='https://hh.ru/vacancy/123',
        )
        self.client.force_login(college_user)
        url = reverse('update_practice_status', args=[internship.pk])
        response = self.client.post(url, {'status': 'approved', 'comment': 'Подходит для ПМ.02', 'tab': 'parsed'})
        self.assertRedirects(response, reverse('college_dashboard', query={'tab': 'parsed'}))
        internship.refresh_from_db()
        self.assertEqual(internship.practice_status, 'approved')
        self.assertEqual(internship.practice_comment, 'Подходит для ПМ.02')

    def test_user_admin_inherits_base_user_admin_and_profile_shows_student_tabs(self):
        user_admin = admin.site._registry[get_user_model()]
        self.assertIsInstance(user_admin, BaseUserAdmin)

        applicant = get_user_model().objects.get(username='applicant')
        self.client.force_login(applicant)
        response = self.client.get(reverse('profile'))
        self.assertContains(response, 'Кабинет студента')
