from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse

from applications.models import Application, Notification
from users.models import Resume

from .forms import InternshipForm
from .models import Internship


@override_settings(STORAGES={
    **settings.STORAGES,
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class CatalogSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        employer = get_user_model().objects.create_user(username='employer', role='employer')
        cls.developer = Internship.objects.create(
            title='Стажёр C++',
            company='Норд',
            city='Москва',
            direction='backend',
            language='cpp',
            minimum_course=2,
            salary=65000,
            schedule='flexible',
            duration='3_months',
            work_format='hybrid',
            employer=employer,
        )
        cls.analyst = Internship.objects.create(
            title='Аналитик данных',
            company='Стажёр Лаб',
            city='Казань',
            direction='data',
            language='sql',
            salary=49000,
            schedule='part_time',
            duration='2_months',
            work_format='remote',
            employer=employer,
        )

    def test_query_matches_title_or_company_without_cyrillic_case(self):
        response = self.client.get(reverse('home'), {'q': '  СТАЖЁР  '})

        self.assertQuerySetEqual(
            response.context['internships'], [self.developer, self.analyst], ordered=False
        )
        self.assertEqual(response.context['selected_query'], 'СТАЖЁР')

    def test_query_matches_punctuation_literally(self):
        home = reverse('home')

        response = self.client.get(home, {'q': 'C++'})
        self.assertQuerySetEqual(response.context['internships'], [self.developer])

        response = self.client.get(home, {'q': '.*'})
        self.assertQuerySetEqual(response.context['internships'], [])
        self.assertContains(response, 'Стажировки не найдены')

    def test_search_combines_with_filters_and_reset_keeps_query(self):
        home = reverse('home')
        query = 'стажёр'
        response = self.client.get(home, {
            'q': query,
            'direction': 'backend',
            'language': 'cpp',
            'course': '3',
            'city': 'москва',
            'schedule': 'flexible',
            'work_format': 'hybrid',
        })

        self.assertQuerySetEqual(response.context['internships'], [self.developer])
        reset_url = f'{home}?{urlencode({"q": query})}'
        self.assertContains(response, f'href="{reset_url}"')

        reset_response = self.client.get(reset_url)
        self.assertFalse(reset_response.context['has_filters'])
        self.assertQuerySetEqual(
            reset_response.context['internships'], [self.developer, self.analyst], ordered=False
        )

    def test_course_matches_eligible_and_unrestricted_listings(self):
        home = reverse('home')

        response = self.client.get(home, {'course': '1'})
        self.assertQuerySetEqual(response.context['internships'], [self.analyst])

        response = self.client.get(home, {'course': '2'})
        self.assertQuerySetEqual(
            response.context['internships'], [self.developer, self.analyst], ordered=False
        )

    def test_catalog_offers_only_courses_one_to_four(self):
        response = self.client.get(reverse('home'), {'course': '5'})

        self.assertEqual([value for value, _ in response.context['course_choices']], [1, 2, 3, 4])
        self.assertIsNone(response.context['selected_course'])

    def test_catalog_ignores_the_removed_salary_filter(self):
        response = self.client.get(reverse('home'), {'salary': '100000'})

        self.assertNotContains(response, 'name="salary"')
        self.assertFalse(response.context['has_extra_filters'])
        self.assertQuerySetEqual(
            response.context['internships'], [self.developer, self.analyst], ordered=False
        )

    def test_listing_form_allows_legacy_course_only_on_its_existing_listing(self):
        new_field = InternshipForm().fields['minimum_course']
        self.assertEqual([value for value, _ in new_field.choices], ['', 1, 2, 3, 4])

        self.developer.minimum_course = 5
        existing_field = InternshipForm(instance=self.developer).fields['minimum_course']
        self.assertEqual([value for value, _ in existing_field.choices], ['', 1, 2, 3, 4, 5])

    def test_language_matches_listings_independently_of_direction(self):
        response = self.client.get(reverse('home'), {'language': 'sql'})

        self.assertQuerySetEqual(response.context['internships'], [self.analyst])

    def test_city_filter_accepts_multiple_catalog_cities(self):
        response = self.client.get(reverse('home'), {'city': ['москва', 'Казань', 'Неизвестный город']})

        self.assertEqual(response.context['selected_cities'], ['Москва', 'Казань'])
        self.assertEqual(len(response.context['city_choices']), 15)
        self.assertQuerySetEqual(
            response.context['internships'], [self.developer, self.analyst], ordered=False
        )
        self.assertContains(response, 'name="city" value="Москва" checked')
        self.assertContains(response, 'name="city" value="Казань" checked')

    def test_employer_city_picker_uses_the_catalog_choices(self):
        self.client.force_login(self.developer.employer)

        response = self.client.get(reverse('create_internship'))

        self.assertContains(response, 'type="radio" form="internship-editor" name="city"', count=15)
        self.assertContains(response, 'name="city" value="Санкт-Петербург"')
        self.assertContains(response, 'class="button button-primary city-confirm"')

    def test_employer_city_field_preserves_only_its_own_legacy_city(self):
        legacy_city = 'Старый город'
        self.developer.city = legacy_city

        new_city_field = InternshipForm().fields['city']
        self.assertEqual(new_city_field.clean(''), '')
        with self.assertRaises(ValidationError):
            new_city_field.clean(legacy_city)

        saved_city_field = InternshipForm(instance=self.developer).fields['city']
        self.assertEqual(saved_city_field.clean(legacy_city), legacy_city)

    def test_applicant_can_apply_from_the_catalog(self):
        applicant = get_user_model().objects.create_user(username='applicant', role='applicant')
        Resume.objects.create(user=applicant)
        Notification.objects.create(user=applicant, message='Уведомление', link='/')
        self.client.force_login(applicant)
        application_url = reverse('apply_internship', args=[self.developer.pk])

        response = self.client.get(reverse('home'))
        self.assertContains(response, f'action="{application_url}"')
        self.assertContains(response, 'Уведомления, непрочитанных 1')

        response = self.client.post(application_url)
        self.assertRedirects(response, reverse('home'))
        self.assertTrue(Application.objects.filter(applicant=applicant, internship=self.developer).exists())

    def test_employer_can_create_and_edit_a_listing(self):
        self.client.force_login(self.developer.employer)
        fields = {
            'title': 'Стажёр Go-разработчик',
            'company': 'Норд',
            'direction': 'backend',
            'language': 'go',
            'city': 'Москва',
            'minimum_course': 2,
            'salary': 60000,
            'schedule': 'flexible',
            'duration': '3_months',
            'work_format': 'hybrid',
            'requirements': 'Основы Go',
            'conditions': 'Работа с наставником',
        }

        response = self.client.post(reverse('create_internship'), fields)
        self.assertRedirects(response, reverse('my_internships'))
        internship = Internship.objects.get(title=fields['title'], employer=self.developer.employer)
        self.assertTrue(internship.is_published)
        self.assertContains(self.client.get(reverse('home')), internship.title)

        fields['salary'] = 70000
        response = self.client.post(reverse('edit_internship', args=[internship.pk]), fields)
        self.assertRedirects(response, reverse('my_internships'))
        internship.refresh_from_db()
        self.assertEqual(internship.salary, 70000)

    def test_unpublishing_a_listing_keeps_existing_applications(self):
        applicant = get_user_model().objects.create_user(username='applicant', role='applicant')
        second_applicant = get_user_model().objects.create_user(username='second', role='applicant')
        Resume.objects.create(user=second_applicant)
        existing = Application.objects.create(applicant=applicant, internship=self.developer)
        self.client.force_login(self.developer.employer)
        publication_url = reverse('set_internship_publication', args=[self.developer.pk])

        self.assertRedirects(
            self.client.post(publication_url, {'publication': 'unpublish'}), reverse('my_internships')
        )
        responses = self.client.get(reverse('internship_applications', args=[self.developer.pk]))
        self.assertQuerySetEqual(responses.context['applications'], [existing])
        self.assertNotContains(self.client.get(reverse('home')), self.developer.title)

        self.client.force_login(second_applicant)
        self.client.post(reverse('apply_internship', args=[self.developer.pk]))
        self.assertFalse(Application.objects.filter(applicant=second_applicant).exists())

        self.client.force_login(self.developer.employer)
        self.client.post(publication_url, {'publication': 'publish'})
        self.assertContains(self.client.get(reverse('home')), self.developer.title)

    def test_other_employers_cannot_manage_a_listing(self):
        other = get_user_model().objects.create_user(username='other-employer', role='employer')
        self.client.force_login(other)

        response = self.client.post(
            reverse('set_internship_publication', args=[self.developer.pk]), {'publication': 'unpublish'}
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.get(reverse('internship_applications', args=[self.developer.pk])).status_code, 404)
