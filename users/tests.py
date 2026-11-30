from django.conf import settings
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.test import TestCase, override_settings
from django.urls import reverse

from applications.models import Notification
from internships.models import Internship, PracticeReview

from .forms import RegisterForm, ResumeForm
from .models import CollegeProfile, CompanyProfile, Resume


@override_settings(STORAGES={
    **settings.STORAGES,
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class AccountEntryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = 'CatalogTesting2026!'
        for role in ('applicant', 'employer'):
            get_user_model().objects.create_user(
                username=role, email=f'{role}@example.com', password=cls.password, role=role,
            )

    def test_login_redirects_according_to_the_account_role(self):
        for role, selected_role, destination in (
            ('applicant', 'employer', 'profile'),
            ('employer', 'applicant', 'my_internships'),
        ):
            with self.subTest(role=role):
                response = self.client.post(reverse('login', query={'role': selected_role}), {
                    'email': f'{role}@example.com', 'password': self.password,
                })
                self.assertRedirects(response, reverse(destination))
                self.client.logout()

    def test_employer_login_links_to_employer_registration(self):
        register_url = reverse('register', query={'role': 'employer'})
        response = self.client.get(reverse('login', query={'role': 'employer'}))

        self.assertContains(response, f'href="{register_url}"')
        self.assertEqual(self.client.get(register_url).context['form']['role'].value(), 'employer')

    def test_employer_registration_creates_an_account(self):
        details = {
            'full_name': 'Новый работодатель',
            'email': 'Recruiter@example.com',
            'password1': self.password,
            'password2': self.password,
            'role': 'employer',
        }
        response = self.client.post(reverse('register'), details)

        self.assertRedirects(response, reverse('login', query={'role': 'employer'}))
        account = get_user_model().objects.get(email='recruiter@example.com')
        self.assertEqual(account.role, 'employer')
        self.assertTrue(account.check_password(self.password))

        response = self.client.post(reverse('register'), details)
        self.assertContains(response, 'Пользователь с такой почтой уже зарегистрирован.')

    def test_login_resumes_a_protected_local_page(self):
        destination = reverse('create_internship')
        response = self.client.post(reverse('login'), {
            'email': 'employer@example.com', 'password': self.password, 'next': destination,
        })

        self.assertRedirects(response, destination)

    def test_resume_editing_and_saved_view_use_the_new_form(self):
        applicant = get_user_model().objects.get(username='applicant')
        self.client.force_login(applicant)
        url = reverse('resume')
        self.assertContains(self.client.get(url), 'Сохранить резюме')

        response = self.client.post(url, {'education': 'Технический колледж', 'direction': 'Frontend'})

        self.assertRedirects(response, url)
        self.assertEqual(Resume.objects.get(user=applicant).direction, 'Frontend')
        self.assertContains(self.client.get(url), 'Технический колледж')
        self.assertContains(self.client.get(url), 'Frontend')

    def test_switching_away_from_college_ignores_stale_college_fields(self):
        form = RegisterForm({
            'full_name': 'Студент ИТ',
            'email': 'student-switch@example.com',
            'password1': self.password,
            'password2': self.password,
            'role': 'applicant',
            'contact_email': 'not-an-email',
        })
        self.assertTrue(form.is_valid(), form.errors)

    def test_register_form_rejects_overlong_college_phone(self):
        form = RegisterForm({
            'full_name': 'Представитель',
            'email': 'college-long@example.com',
            'password1': self.password,
            'password2': self.password,
            'role': 'college',
            'college_name': 'Колледж связи',
            'position': 'Методист',
            'contact_phone': '8' * 31,
            'contact_email': 'college@example.com',
        })
        self.assertFalse(form.is_valid())
        self.assertIn('contact_phone', form.errors)

    def test_resume_form_validates_empty_and_out_of_range_values(self):
        self.assertFalse(ResumeForm({}).is_valid())
        self.assertFalse(ResumeForm({'course': 0}).is_valid())
        self.assertFalse(ResumeForm({'course': 7}).is_valid())
        self.assertFalse(ResumeForm({'graduation_year': 1999}).is_valid())
        self.assertFalse(ResumeForm({'graduation_year': 2050}).is_valid())
        self.assertTrue(ResumeForm({'course': 3, 'graduation_year': 2027}).is_valid())

    def test_college_waiting_reflects_status_and_redirects_when_approved(self):
        college_user = get_user_model().objects.create_user(
            username='college', email='college@example.com', password=self.password, role='college',
        )
        profile = CollegeProfile.objects.create(
            user=college_user,
            college_name='ИТ-Колледж',
            position='Руководитель практики',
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

    def test_update_practice_status_notifies_employer_and_handles_repeat_post(self):
        college_user = get_user_model().objects.create_user(
            username='college-reviewer', email='reviewer@example.com', password=self.password, role='college',
        )
        CollegeProfile.objects.create(
            user=college_user,
            college_name='Политех',
            position='Куратор',
            contact_phone='+79991112233',
            contact_email='curator@poly.ru',
            status='approved',
        )
        employer = get_user_model().objects.get(username='employer')
        company = CompanyProfile.objects.create(user=employer, name='Техно')
        internship = Internship.objects.create(
            title='Практика Backend',
            company_profile=company,
            direction='backend',
            salary=0,
            schedule='flexible',
            duration='2_months',
            work_format='remote',
            requirements='Python',
            conditions='Наставник',
        )
        PracticeReview.objects.create(internship=internship)
        self.client.force_login(college_user)
        url = reverse('update_practice_status', args=[internship.pk])

        self.assertRedirects(
            self.client.post(url, {'status': 'approved', 'comment': 'Подходит для ПМ.02'}),
            reverse('college_dashboard', query={'tab': 'pending'}),
        )
        internship.refresh_from_db()
        self.assertEqual(internship.practice_status, 'approved')
        self.assertEqual(internship.practice_comment, 'Подходит для ПМ.02')
        self.assertTrue(Notification.objects.filter(user=employer, link=reverse('my_internships')).exists())

        repeat_response = self.client.post(url, {'status': 'approved', 'comment': 'Подходит для ПМ.02'})
        self.assertRedirects(repeat_response, reverse('college_dashboard'))

    def test_user_admin_inherits_base_user_admin_and_profile_shows_student_tabs(self):
        user_admin = admin.site._registry[get_user_model()]
        self.assertIsInstance(user_admin, BaseUserAdmin)

        applicant = get_user_model().objects.get(username='applicant')
        self.client.force_login(applicant)
        response = self.client.get(reverse('profile'))
        self.assertContains(response, 'Кабинет студента')
