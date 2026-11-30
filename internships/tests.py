from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse

from applications.models import Application, Notification
from users.models import CompanyProfile, Resume, sync_skills

from .forms import InternshipForm
from .models import Internship, PracticeReview


@override_settings(STORAGES={
    **settings.STORAGES,
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class CatalogSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        employer = get_user_model().objects.create_user(username='employer', role='employer')
        nord = CompanyProfile.objects.create(user=employer, name='Норд', city='Москва')
        lab = CompanyProfile.objects.create(user=employer, name='Стажёр Лаб', city='Казань')
        cls.developer = Internship.objects.create(
            title='Стажёр C++',
            company_profile=nord,
            city='Москва',
            direction='backend',
            language='cpp',
            minimum_course=2,
            salary=65000,
            schedule='flexible',
            duration='3_months',
            work_format='hybrid',
        )
        cls.analyst = Internship.objects.create(
            title='Аналитик данных',
            company_profile=lab,
            city='Казань',
            direction='data',
            language='sql',
            salary=49000,
            schedule='part_time',
            duration='2_months',
            work_format='remote',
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

    def test_catalog_offers_courses_one_to_six(self):
        response = self.client.get(reverse('home'), {'course': '7'})

        self.assertEqual([value for value, _ in response.context['course_choices']], [1, 2, 3, 4, 5, 6])
        self.assertIsNone(response.context['selected_course'])

    def test_catalog_ignores_the_removed_salary_filter(self):
        response = self.client.get(reverse('home'), {'salary': '100000'})

        self.assertNotContains(response, 'name="salary"')
        self.assertFalse(response.context['has_extra_filters'])
        self.assertQuerySetEqual(
            response.context['internships'], [self.developer, self.analyst], ordered=False
        )

    def test_listing_form_offers_courses_one_to_six(self):
        new_field = InternshipForm().fields['minimum_course']
        self.assertEqual([value for value, _ in new_field.choices], ['', 1, 2, 3, 4, 5, 6])

        self.developer.minimum_course = 5
        existing_field = InternshipForm(instance=self.developer).fields['minimum_course']
        self.assertEqual([value for value, _ in existing_field.choices], ['', 1, 2, 3, 4, 5, 6])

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
            'entry_level': 'zero',
            'skills': 'Go, PostgreSQL, Docker',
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
        internship = Internship.objects.get(title=fields['title'], company_profile__user=self.developer.employer)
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

    def test_invalid_catalog_filter_values_are_ignored(self):
        response = self.client.get(reverse('home'), {
            'direction': 'unknown',
            'language': 'brainfuck',
            'schedule': 'nights',
            'work_format': 'space',
        })
        self.assertFalse(response.context['has_filters'])
        self.assertQuerySetEqual(
            response.context['internships'], [self.developer, self.analyst], ordered=False
        )

    def test_city_filter_does_not_match_substring_cities(self):
        sib = CompanyProfile.objects.create(user=self.developer.employer, name='Сибирь')
        omsk_co = CompanyProfile.objects.create(user=self.developer.employer, name='ОмскТех')
        tomsk = Internship.objects.create(
            title='Стажёр QA',
            company_profile=sib,
            city='Томск',
            direction='qa',
            salary=0,
            schedule='flexible',
            duration='1_month',
            work_format='remote',
        )
        omsk = Internship.objects.create(
            title='Стажёр DevOps',
            company_profile=omsk_co,
            city='Омск',
            direction='devops',
            salary=30000,
            schedule='full_time',
            duration='3_months',
            work_format='office',
        )
        response = self.client.get(reverse('home'), {'city': 'Омск'})
        self.assertQuerySetEqual(response.context['internships'], [omsk])
        self.assertNotIn(tomsk, response.context['internships'])

    def test_practice_status_labels_and_recheck_on_edit(self):
        PracticeReview.objects.create(internship=self.developer, status='rejected')
        PracticeReview.objects.create(internship=self.analyst, status='approved')

        home_response = self.client.get(reverse('home'))
        self.assertContains(home_response, 'Подходит для практики · подтверждено')
        self.assertContains(home_response, 'Без оплаты') if self.analyst.salary == 0 else None

        self.client.force_login(self.developer.employer)
        self.client.post(reverse('edit_internship', args=[self.developer.pk]), {
            'title': self.developer.title,
            'company': self.developer.company,
            'direction': self.developer.direction,
            'language': self.developer.language,
            'entry_level': 'zero',
            'city': self.developer.city,
            'minimum_course': self.developer.minimum_course,
            'salary': 0,
            'schedule': self.developer.schedule,
            'duration': self.developer.duration,
            'work_format': self.developer.work_format,
            'practice_available': 'on',
            'requirements': 'C++',
            'conditions': 'Ментор',
        })
        self.developer.refresh_from_db()
        self.assertEqual(self.developer.practice_status, 'pending')
        self.assertContains(self.client.get(reverse('home')), 'Без оплаты')
        self.assertContains(self.client.get(reverse('home')), 'Заявлено для практики · на проверке')

    def test_applicant_sees_applied_badge_and_next_preserves_local_filters(self):
        applicant = get_user_model().objects.create_user(username='student-filter', role='applicant')
        Resume.objects.create(user=applicant, education='Колледж')
        self.client.force_login(applicant)

        filtered_url = f"{reverse('home')}?direction=backend"
        response = self.client.post(
            reverse('apply_internship', args=[self.developer.pk]),
            {'next': filtered_url},
        )
        self.assertRedirects(response, filtered_url)
        self.assertContains(self.client.get(filtered_url), 'Вы откликнулись')

        external_response = self.client.post(
            reverse('apply_internship', args=[self.analyst.pk]),
            {'next': 'https://evil.example/'},
        )
        self.assertRedirects(external_response, reverse('home'))

    def test_detail_page_increments_views_and_saved_toggle_works(self):
        detail_url = reverse('internship_detail', args=[self.developer.pk])
        self.assertContains(self.client.get(detail_url), self.developer.title)
        self.developer.refresh_from_db()
        self.assertEqual(self.developer.views_count, 1)

        applicant = get_user_model().objects.create_user(username='saved-student', role='applicant')
        self.client.force_login(applicant)
        self.assertContains(self.client.get(detail_url), 'Отправить отклик')
        self.assertRedirects(
            self.client.post(reverse('toggle_saved_internship', args=[self.developer.pk])),
            detail_url,
        )
        self.assertContains(self.client.get(detail_url), 'В избранном')
        self.assertContains(self.client.get(reverse('saved_internships')), self.developer.title)

    def test_only_the_employer_can_open_their_unpublished_listing(self):
        self.developer.is_published = False
        self.developer.save(update_fields=['is_published'])
        detail_url = reverse('internship_detail', args=[self.developer.pk])

        self.assertEqual(self.client.get(detail_url).status_code, 404)

        other = get_user_model().objects.create_user(username='non-owner', role='employer')
        self.client.force_login(other)
        self.assertEqual(self.client.get(detail_url).status_code, 404)

        self.client.force_login(self.developer.employer)
        self.assertContains(self.client.get(detail_url), self.developer.title)
        self.developer.refresh_from_db()
        self.assertEqual(self.developer.views_count, 0)

    def test_duplicate_internship_creates_unpublished_copy(self):
        self.client.force_login(self.developer.employer)
        response = self.client.post(reverse('duplicate_internship', args=[self.developer.pk]))
        copy = Internship.objects.get(title=f'{self.developer.title} (копия)')
        self.assertFalse(copy.is_published)
        self.assertRedirects(response, reverse('edit_internship', args=[copy.pk]))

    def test_employer_company_profile_candidates_and_withdraw(self):
        self.client.force_login(self.developer.employer)
        self.client.post(reverse('company_profile'), {
            'name': 'Норд Тех',
            'city': 'Москва',
            'tech_stack': 'C++, Go, Docker',
        })
        self.assertEqual(self.developer.employer.company_profiles.first().name, 'Норд Тех')

        student = get_user_model().objects.create_user(username='cand-student', role='applicant', full_name='Тест Студент')
        r = Resume.objects.create(user=student, education='ИТМО', looking_for_practice=True)
        sync_skills(r.skills, 'C++, Git')
        cand_response = self.client.get(reverse('employer_candidates'), {'practice': '1'})
        self.assertContains(cand_response, 'Тест Студент')

        self.client.post(reverse('invite_candidate', args=[student.pk]), {
            'internship_id': self.developer.pk,
            'message': 'Ждём вас!',
        })
        self.assertTrue(Notification.objects.filter(user=student).exists())

        self.client.force_login(student)
        self.client.post(reverse('apply_internship', args=[self.developer.pk]), {
            'cover_letter': 'Очень хочу на стажировку',
            'for_practice': '1',
        })
        app = Application.objects.get(applicant=student, internship=self.developer)
        self.assertTrue(app.for_practice)
        self.assertRedirects(self.client.post(reverse('withdraw_application', args=[app.pk])), reverse('my_applications'))
        self.assertFalse(Application.objects.filter(pk=app.pk).exists())
