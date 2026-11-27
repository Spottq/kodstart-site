from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Resume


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
