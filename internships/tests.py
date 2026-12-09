from unittest.mock import patch
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from applications.models import Application
from users.models import CollegeProfile

from .forms import InternshipForm
from .models import Internship, ParseRun, PracticeReview
from .parsers.base import ParsedInternship
from .parsers.fut import FutureTodayParser
from .parsers.runner import run_parsers
from .parsers.superjob import SuperJobParser
from .specialties import SPECIALTIES, classify_internship


class SpecialtyClassifierTests(TestCase):
    def test_accepts_all_15_kmpo_specialties(self):
        samples = {
            '09.02.06': ('Стажёр системный администратор Linux', '', ['Linux', 'Cisco']),
            '09.02.07': ('Стажёр Python / Django веб-разработчик', '', ['Python', 'SQL']),
            '09.02.11': ('Стажёр QA-инженер автотестирование Java', '', ['Java', 'QA']),
            '09.02.12': ('Стажёр технической поддержки Service Desk', '', ['Helpdesk']),
            '09.02.13': ('Стажёр Machine Learning / аналитик данных', '', ['ML', 'Python']),
            '38.02.01': ('Стажёр бухгалтер / помощник экономиста 1С', '', ['1С:Бухгалтерия']),
            '38.02.02': ('Стажёр в отдел страхования ОСАГО / андеррайтинг', '', ['Страхование']),
            '38.02.03': ('Стажёр по транспортной логистике и ВЭД', '', ['Логистика']),
            '38.02.06': ('Стажёр финансовый аналитик / казначейство', '', ['Финансы']),
            '38.02.07': ('Стажёр банковского дела / кредитный отдел', '', ['Банковское дело']),
            '40.02.04': ('Помощник юриста по договорной работе', '', ['Юриспруденция']),
            '46.02.01': ('Стажёр делопроизводитель / архивариус', '', ['Документооборот']),
            '46.02.02': ('Стажёр по электронному документообороту (ЭДО / Directum)', '', ['ЭДО']),
            '43.02.16': ('Стажёр менеджер по туризму и бронированию отелей', '', ['Туризм']),
            '21.02.19': ('Стажёр специалист по землеустройству и кадастру', '', ['Кадастр']),
        }
        self.assertEqual(len(samples), len(SPECIALTIES))
        for expected_code, (title, desc, skills) in samples.items():
            with self.subTest(specialty=expected_code):
                result = classify_internship(title, desc, skills=skills, is_internship_source=True)
                self.assertIsNotNone(result, f'Expected {expected_code} to match, got None')
                self.assertEqual(result[0], expected_code)

    def test_rejects_unrelated_and_senior_vacancies(self):
        rejected = [
            ('Врач-стажёр уролог', 'Здравоохранение', True),
            ('Стажёр в медицинский отдел (Medical Affairs)', 'Фармацевтика', True),
            ('Помощник риелтора (ученик-стажёр)', 'Продажа квартир', True),
            ('Стажёр продавец-кассир в магазин', '', True),
            ('Стажёр повар-бариста', '', True),
            ('Стажёр SMM-менеджер и таргетолог', '', True),
            ('Слесарь-сварщик стажёр', '', True),
            ('Senior Python Developer', '', False),
            ('Главный бухгалтер', '', False),
            ('Старший юрист налоговой практики', '', True),
            ('Лоцман-стажер', '', True),
            ('Ремонтировщик плоскостных спортивных сооружений, помощник водителя льдоуборочного комбайна', '', False),
            ('Судебный юрист по банкротству в ex-international law firm', '', False),
            ('Менеджер по международной логистике / International Logistics Specialist', '', False),
            ('Лидерская программа Curiosity', 'Программа для выпускников вузов', True),
            ('Стажёр-аналитик 1С', 'Только для студентов магистратуры и 5-го курса', True),
            ('Python разработчик (5+ лет опыта)', 'Обычная вакансия без стажировки', False),
        ]
        for title, desc, is_intern_src in rejected:
            with self.subTest(title=title):
                self.assertIsNone(
                    classify_internship(title, desc, is_internship_source=is_intern_src)
                )

    def test_rejects_higher_education_unless_college_mentioned(self):
        self.assertIsNone(
            classify_internship(
                'Стажёр по ведению бухгалтерского учета',
                'Недавние выпускники вузов',
                education='Высшее образование — бакалавриат',
                is_internship_source=False,
            )
        )
        self.assertIsNotNone(
            classify_internship(
                'Бухгалтер-стажер',
                'Подходит выпускникам вузов и колледжей (СПО)',
                education='Среднее профессиональное образование',
                is_internship_source=False,
            )
        )
        self.assertIsNotNone(
            classify_internship(
                'Помощник юриста (стажировка)',
                'Уверенный пользователь ПК',
                education='Общее образование',
                is_internship_source=False,
            )
        )


class ParserRunnerTests(TestCase):
    def test_run_parsers_filters_deduplicates_and_preserves_college_listings(self):
        college_user = get_user_model().objects.create_user(username='col-test', role='college')
        CollegeProfile.objects.create(
            user=college_user,
            college_name='КМПО РАНХиГС',
            position='Куратор',
            contact_phone='+74950000000',
            contact_email='c@kmpo.ru',
            status='approved',
        )
        manual = Internship.objects.create(
            title='Ручная стажировка КМПО',
            company_name='Партнёр',
            specialty='09.02.07',
            origin='college',
            source_key='college',
            source_name='Колледж КМПО',
            source_url='https://example.com/same-url',
            added_by=college_user,
        )

        fake_items = [
            ParsedInternship(
                external_id='101',
                source_key='habr',
                source_name='Хабр Карьера',
                source_url='https://career.habr.com/vacancies/101',
                title='Стажёр Python разработчик',
                company_name='ТехКо',
                city='Москва',
                skills=['Python', 'Django'],
                is_internship_source=True,
            ),
            ParsedInternship(
                external_id='102',
                source_key='habr',
                source_name='Хабр Карьера',
                source_url='https://career.habr.com/vacancies/102',
                title='Стажёр врач-терапевт',
                company_name='Клиника',
                city='Москва',
                is_internship_source=True,
            ),
            ParsedInternship(
                external_id='103',
                source_key='habr',
                source_name='Хабр Карьера',
                source_url='https://example.com/same-url',
                title='Стажёр программист Python',
                company_name='Другая компания',
                is_internship_source=True,
            ),
        ]

        class FakeHabrParser:
            source_key = 'habr'
            source_name = 'Хабр Карьера'

            def fetch(self):
                return fake_items

        with patch('internships.parsers.runner.get_active_parsers', return_value=[FakeHabrParser()]):
            runs = run_parsers()
            self.assertEqual(len(runs), 1)
            self.assertEqual(runs[0].fetched_count, 3)
            self.assertEqual(runs[0].saved_count, 1)
            self.assertEqual(runs[0].filtered_out_count, 1)
            self.assertEqual(ParseRun.objects.count(), 1)


            runs2 = run_parsers()
            self.assertEqual(runs2[0].saved_count, 0)
            self.assertEqual(runs2[0].updated_count, 1)
            manual.refresh_from_db()
            self.assertEqual(manual.origin, 'college')
            self.assertEqual(manual.title, 'Ручная стажировка КМПО')
            self.assertEqual(Internship.objects.filter(origin='parsed').count(), 1)

    def test_fut_parser_builds_company_alias_url_and_caption(self):
        parser = FutureTodayParser()
        parsed = parser._parse_item({
            'uuid': 'abc-123',
            'title': 'Стажировка в Б1',
            'alias': 'intern-b1',
            'generatedLink': '/internship/b1/intern-b1?utm_source=fut&utm_medium=catalog',
            'company': {'alias': 'b1', 'caption': 'Б1'},
            'description': 'Аудит и бухучёт',
            'tags': [{'caption': 'Москва'}],
        })
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.source_url, 'https://fut.ru/internship/b1/intern-b1')
        self.assertEqual(parsed.company_name, 'Б1')

    def test_superjob_parser_maps_fields_and_education(self):
        parser = SuperJobParser()
        base_payload = {
            'id': 47211130,
            'profession': 'Стажёр программист Python',
            'firm_name': 'ТехКо',
            'town': {'title': 'Москва'},
            'payment_from': 50000,
            'payment_to': 70000,
            'currency': 'rub',
            'link': 'https://www.superjob.ru/vakansii/stazher-python-47211130.html',
            'education': {'title': 'Не имеет значения'},
            'place_of_work': {'title': 'На территории работодателя'},
            'type_of_work': {'title': 'Полный рабочий день'},
            'candidat': 'Знание Python',
            'work': 'Разработка веб-сервисов',
            'professionalSkills': [{'title': 'Python'}, {'title': 'SQL'}],
            'catalogues': [{'title': 'IT', 'positions': [{'title': 'Программирование'}]}],
            'date_published': 1796805180,
        }
        parsed = parser._parse_item(base_payload)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.company_name, 'ТехКо')
        self.assertEqual(parsed.work_format, 'office')
        self.assertEqual(parsed.schedule, 'full_time')
        self.assertEqual(parsed.education, 'Не имеет значения')
        self.assertIsNotNone(
            classify_internship(
                parsed.title,
                f'{parsed.requirements}\n{parsed.conditions}',
                skills=parsed.skills,
                category=parsed.raw_category,
                education=parsed.education,
                is_internship_source=parsed.is_internship_source,
            )
        )


        uni_payload = {**base_payload, 'education': {'title': 'Высшее'}}
        parsed_uni = parser._parse_item(uni_payload)
        self.assertIsNone(
            classify_internship(
                parsed_uni.title,
                f'{parsed_uni.requirements}\n{parsed_uni.conditions}',
                skills=parsed_uni.skills,
                category=parsed_uni.raw_category,
                education=parsed_uni.education,
                is_internship_source=parsed_uni.is_internship_source,
            )
        )


@override_settings(STORAGES={
    **settings.STORAGES,
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class CatalogAndCollegeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.college_user = get_user_model().objects.create_user(
            username='college-mgr', email='college-mgr@kmpo.ru', role='college'
        )
        cls.college_profile = CollegeProfile.objects.create(
            user=cls.college_user,
            college_name='КМПО РАНХиГС',
            position='Руководитель практики',
            contact_phone='+74951112233',
            contact_email='practice@kmpo.ru',
            status='approved',
        )
        cls.it_item = Internship.objects.create(
            title='Стажёр Python / Django',
            company_name='СеверТех',
            specialty='09.02.07',
            origin='parsed',
            source_key='habr',
            source_name='Хабр Карьера',
            source_url='https://career.habr.com/vacancies/1',
            city='Москва',
            work_format='hybrid',
            schedule='part_time',
            minimum_course=2,
            salary=55000,
        )
        cls.econ_item = Internship.objects.create(
            title='Стажёр бухгалтер 1С',
            company_name='ФинАудит',
            specialty='38.02.01',
            origin='college',
            source_key='college',
            source_name='Колледж КМПО',
            source_url='https://kmpo.ranepa.ru/practice',
            added_by=cls.college_user,
            city='Казань',
            work_format='office',
            schedule='full_time',
            salary=0,
        )
        PracticeReview.objects.create(
            internship=cls.econ_item,
            college=cls.college_profile,
            status='approved',
            documents_available=True,
        )

    def test_catalog_filters_by_department_specialty_source_and_query(self):
        home = reverse('home')

        res_dept = self.client.get(home, {'department': 'it'})
        self.assertQuerySetEqual(res_dept.context['internships'], [self.it_item])

        res_spec = self.client.get(home, {'specialty': '38.02.01'})
        self.assertQuerySetEqual(res_spec.context['internships'], [self.econ_item])

        res_src = self.client.get(home, {'source': 'college'})
        self.assertQuerySetEqual(res_src.context['internships'], [self.econ_item])

        res_q = self.client.get(home, {'q': '09.02.07'})
        self.assertQuerySetEqual(res_q.context['internships'], [self.it_item])

        res_paid = self.client.get(home, {'paid': '1'})
        self.assertQuerySetEqual(res_paid.context['internships'], [self.it_item])

    def test_search_combines_with_filters_and_reset_keeps_query(self):
        home = reverse('home')
        query = 'стажёр'
        response = self.client.get(home, {
            'q': query,
            'department': 'it',
            'city': 'москва',
            'work_format': 'hybrid',
        })
        self.assertQuerySetEqual(response.context['internships'], [self.it_item])
        reset_url = f'{home}?{urlencode({"q": query})}'
        self.assertContains(response, f'href="{reset_url}"')

    def test_external_redirect_apply_works_for_guest_and_student_without_resume(self):
        go_url = reverse('go_to_source', args=[self.it_item.pk])

        guest_resp = self.client.get(go_url)
        self.assertEqual(guest_resp.status_code, 302)
        self.assertEqual(guest_resp['Location'], self.it_item.source_url)
        self.it_item.refresh_from_db()
        self.assertEqual(self.it_item.clicks_count, 1)

        student = get_user_model().objects.create_user(username='st-go', role='applicant')
        self.client.force_login(student)
        st_resp = self.client.get(go_url)
        self.assertEqual(st_resp.status_code, 302)
        self.assertEqual(st_resp['Location'], self.it_item.source_url)
        self.assertTrue(Application.objects.filter(applicant=student, internship=self.it_item, status='clicked').exists())

    def test_college_can_create_edit_and_unpublish_internship(self):
        self.client.force_login(self.college_user)
        response = self.client.post(reverse('create_internship'), {
            'title': 'Помощник юриста КМПО',
            'company_name': 'ПравоГрупп',
            'specialty': '40.02.04',
            'source_url': 'https://kmpo.ranepa.ru/law',
            'source_name': 'Колледж КМПО',
            'city': 'Москва',
            'work_format': 'office',
            'schedule': 'part_time',
            'duration': '2_months',
            'minimum_course': 2,
            'salary': 35000,
            'requirements': 'Знание ГК РФ',
            'conditions': 'Оформление практики',
        })
        self.assertRedirects(response, reverse('college_dashboard'))
        created = Internship.objects.get(title='Помощник юриста КМПО')
        self.assertEqual(created.origin, 'college')
        self.assertEqual(created.department, 'law_docs')

        self.client.post(reverse('set_internship_publication', args=[created.pk]), {'publication': 'unpublish'})
        created.refresh_from_db()
        self.assertFalse(created.is_published)

    def test_student_cannot_create_internship(self):
        student = get_user_model().objects.create_user(username='st-no-create', role='applicant')
        self.client.force_login(student)
        self.assertRedirects(self.client.get(reverse('create_internship')), reverse('home'))
        self.assertEqual(InternshipForm().fields['minimum_course'].choices[1:], [(1, '1-й курс'), (2, '2-й курс'), (3, '3-й курс'), (4, '4-й курс')])


@override_settings(STORAGES={
    **settings.STORAGES,
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class ApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = 'ApiTesting2026!'
        cls.student = get_user_model().objects.create_user(
            username='api-student@kmpo.ru',
            email='api-student@kmpo.ru',
            password=cls.password,
            full_name='Студент API',
            role='applicant',
        )
        cls.college_user = get_user_model().objects.create_user(
            username='api-college@kmpo.ru',
            email='api-college@kmpo.ru',
            password=cls.password,
            full_name='Куратор API',
            role='college',
        )
        CollegeProfile.objects.create(
            user=cls.college_user,
            college_name='КМПО РАНХиГС',
            position='Куратор',
            contact_phone='+74950000000',
            contact_email='api@kmpo.ru',
            status='approved',
        )
        cls.internship = Internship.objects.create(
            title='Стажёр Python API',
            company_name='КодТех',
            specialty='09.02.07',
            origin='parsed',
            source_key='habr',
            source_name='Хабр Карьера',
            source_url='https://career.habr.com/vacancies/777',
            city='Москва',
            work_format='remote',
            salary=50000,
        )

    def test_cors_preflight_and_public_endpoints(self):
        opt = self.client.options(
            '/api/internships/',
            HTTP_ORIGIN='https://spottq.github.io',
        )
        self.assertEqual(opt.status_code, 204)
        self.assertEqual(opt['Access-Control-Allow-Origin'], 'https://spottq.github.io')

        health = self.client.get('/api/health/', HTTP_ORIGIN='https://spottq.github.io')
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health['Access-Control-Allow-Origin'], 'https://spottq.github.io')
        self.assertEqual(health.json()['internships_count'], 1)

        meta = self.client.get('/api/meta/')
        self.assertEqual(meta.status_code, 200)
        self.assertEqual(len(meta.json()['departments']), 4)

        lst = self.client.get('/api/internships/', {'department': 'it'})
        self.assertEqual(lst.status_code, 200)
        self.assertEqual(lst.json()['total_found'], 1)

    def test_auth_saved_click_and_applications_flow(self):
        login_resp = self.client.post(
            '/api/auth/login/',
            data='{"email":"api-student@kmpo.ru","password":"ApiTesting2026!"}',
            content_type='application/json',
        )
        self.assertEqual(login_resp.status_code, 200)
        token = login_resp.json()['token']
        auth = {'HTTP_AUTHORIZATION': f'Bearer {token}'}

        me = self.client.patch(
            '/api/auth/me/',
            data='{"preferred_specialty":"09.02.07"}',
            content_type='application/json',
            **auth,
        )
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()['user']['preferred_specialty'], '09.02.07')

        tog = self.client.post(f'/api/saved/{self.internship.pk}/toggle/', **auth)
        self.assertTrue(tog.json()['is_saved'])
        self.assertEqual(len(self.client.get('/api/saved/', **auth).json()['items']), 1)

        click = self.client.post(f'/api/internships/{self.internship.pk}/click/', **auth)
        self.assertEqual(click.status_code, 200)
        self.assertEqual(click.json()['source_url'], self.internship.source_url)

        apps = self.client.get('/api/applications/', **auth).json()['items']
        self.assertEqual(len(apps), 1)
        app_id = apps[0]['id']

        upd = self.client.patch(
            f'/api/applications/{app_id}/',
            data='{"status":"applied","student_note":"Откликнулся"}',
            content_type='application/json',
            **auth,
        )
        self.assertEqual(upd.json()['status'], 'applied')

    def test_college_api_dashboard_and_create(self):
        login_resp = self.client.post(
            '/api/auth/login/',
            data='{"email":"api-college@kmpo.ru","password":"ApiTesting2026!"}',
            content_type='application/json',
        )
        token = login_resp.json()['token']
        auth = {'HTTP_AUTHORIZATION': f'Bearer {token}'}

        dash = self.client.get('/api/college/dashboard/?tab=parsed', **auth)
        self.assertEqual(dash.status_code, 200)
        self.assertEqual(dash.json()['counts']['parsed'], 1)

        created = self.client.post(
            '/api/college/internships/',
            data='{"title":"Стажёр 1С Колледж","company_name":"КМПО Партнёр","specialty":"38.02.01","city":"Москва","salary":30000}',
            content_type='application/json',
            **auth,
        )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()['item']['origin'], 'college')


class ParserSanitizationTests(TestCase):
    def test_parse_salary_text_and_sanitize_title(self):
        from .parsers.base import parse_salary_text, sanitize_title_and_salary

        self.assertEqual(parse_salary_text('88 000 ₽'), (88000, 88000, ''))
        self.assertEqual(parse_salary_text('от 45 000 руб.'), (45000, None, ''))
        self.assertEqual(parse_salary_text('до 60 000 ₽'), (None, 60000, ''))
        self.assertEqual(parse_salary_text('30 000 – 50 000 ₽'), (30000, 50000, ''))
        self.assertEqual(parse_salary_text('1 500 $'), (None, None, '1 500 $'))
        self.assertEqual(parse_salary_text('450 ₽ / час'), (None, None, '450 ₽ / час'))

        title, sal_from, sal_to, sal_txt = sanitize_title_and_salary(
            'Специалист по цифровым технологиям аудита \n \n 88 000 ₽',
            None,
            None,
        )
        self.assertEqual(title, 'Специалист по цифровым технологиям аудита')
        self.assertEqual(sal_from, 88000)
        self.assertEqual(sal_to, 88000)
        self.assertEqual(sal_txt, '')

        exact = Internship(title='Тест', company_name='Сбер', specialty='38.02.01', salary=88000, salary_to=88000)
        self.assertEqual(exact.salary_display, '88\u00a0000 ₽')

    def test_changellenge_extracts_clean_title_salary_and_conditions(self):
        from unittest.mock import MagicMock
        from .parsers.changellenge import ChangellengeParser

        sample_html = """
        <div class="new-vacancies-card">
            <a class="new-vacancies-card__link" href="/vacancy/digital-audit-specialist-sber-nizhny-novgorod/">
                <h4 class="new-vacancies-card__title">Специалист по цифровым технологиям аудита</h4>
                <div class="new-vacancies-card__salary">88 000 ₽</div>
            </a>
            <div class="new-vacancies-card__tags">
                <a href="/vacancy/filter/city-is-nizhny-novgorod/">Нижний Новгород</a>
                <a href="/vacancy/filter/schedule-is-full/">Полный день</a>
                <a href="/vacancy/filter/format-is-office/">Офис</a>
            </div>
        </div>
        """
        parser = ChangellengeParser()
        resp = MagicMock()
        resp.text = sample_html
        parser.get = MagicMock(return_value=resp)

        items = parser.fetch()
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item.title, 'Специалист по цифровым технологиям аудита')
        self.assertEqual(item.company_name, 'Сбер')
        self.assertEqual(item.city, 'Нижний Новгород')
        self.assertEqual(item.salary, 88000)
        self.assertEqual(item.salary_to, 88000)
        self.assertEqual(item.work_format, 'office')
        self.assertEqual(item.schedule, 'full_time')
        self.assertEqual(item.conditions, 'Нижний Новгород · Полный день · Офис')

    def test_hh_unescapes_initial_state_and_extracts_compensation_formats(self):
        import html
        import json
        from .parsers.hh import HHParser

        state = {
            'vacancySearchResult': {
                'vacancies': [
                    {
                        'vacancyId': 123456,
                        'name': 'Стажёр-разработчик Unreal Engine 5 / C++',
                        'links': {'desktop': 'https://hh.ru/vacancy/123456?from=search'},
                        'company': {'name': 'ООО Рога', 'visibleName': 'Рога Tech'},
                        'area': {'name': 'Москва'},
                        'compensation': {'from': 60000, 'to': 80000, 'currencyCode': 'RUR', 'mode': 'MONTH'},
                        'workFormats': [{'workFormatsElement': ['REMOTE', 'HYBRID']}],
                        'workScheduleByDays': [{'workScheduleByDaysElement': ['FLEXIBLE']}],
                        'publicationTime': {'$': '2026-12-09T12:00:00+03:00'},
                        'snippet': {'requirement': 'C++', 'responsibility': 'Разработка'},
                    }
                ]
            }
        }
        escaped = html.escape(json.dumps(state), quote=True)
        html_doc = f'<template id="HH-Lux-InitialState">{escaped}</template>'
        items = HHParser()._extract_from_html(html_doc)
        self.assertEqual(len(items), 1)
        it = items[0]
        self.assertEqual(it.company_name, 'Рога Tech')
        self.assertEqual(it.salary, 60000)
        self.assertEqual(it.salary_to, 80000)
        self.assertEqual(it.work_format, 'hybrid')
        self.assertEqual(it.schedule, 'flexible')
        self.assertIsNotNone(it.published_at)

    def test_habr_extracts_city_from_locations_list(self):
        from .parsers.habr import HabrCareerParser

        raw = {
            'id': 999,
            'href': '/vacancies/999',
            'title': 'Стажер Backend',
            'company': {'title': 'Техно'},
            'location': None,
            'locations': [{'title': 'Санкт-Петербург'}, {'title': 'Москва'}],
            'remoteWork': False,
            'salary': {'from': 52000, 'to': None, 'currency': 'rur', 'formatted': 'от 52 000 ₽'},
            'employment': 'full_time',
            'skills': [],
            'divisions': [],
            'salaryQualification': {'title': 'Intern'},
        }
        it = HabrCareerParser()._parse_item(raw)
        self.assertEqual(it.city, 'Москва')
        self.assertEqual(it.salary, 52000)
        self.assertEqual(it.salary_text, '')
        self.assertEqual(it.work_format, 'office')

    def test_normalize_schedule_and_hh_detail_enrichment(self):
        import html
        import json
        from .parsers.base import ParsedInternship, normalize_schedule
        from .parsers.hh import HHParser

        self.assertEqual(normalize_schedule('График 4/2'), 'shift')
        self.assertEqual(normalize_schedule('Сменный график 2/2'), 'shift')
        self.assertEqual(normalize_schedule('Гибкий график'), 'flexible')
        self.assertEqual(normalize_schedule('Неполный день, 20 часов в неделю'), 'part_time')
        self.assertEqual(normalize_schedule('Полный день 5/2'), 'full_time')

        detail_state = {
            'vacancyView': {
                'vacancyFull': {
                    'vacancy': {
                        'description': (
                            '<p>Стажировка в туризме</p>'
                            '<p><strong>Требования:</strong></p>'
                            '<ul><li>Грамотная речь</li><li>Желание учиться</li></ul>'
                            '<p><strong>Условия:</strong></p>'
                            '<ul><li>Офис в Москве</li><li>Еженедельные выплаты</li></ul>'
                        ),
                        'keySkills': ['Телефонные переговоры', 'Навыки продаж'],
                        'workScheduleByDays': ['FOUR_ON_TWO_OFF'],
                        'workingHours': ['HOURS_8'],
                        'workFormats': ['ON_SITE'],
                        'employmentForm': 'FULL',
                    }
                }
            }
        }
        item = ParsedInternship(
            external_id='139748761',
            source_key='hh',
            source_name='hh.ru',
            source_url='https://hh.ru/vacancy/139748761',
            title='Менеджер по туризму/стажер',
            company_name='Travelsbaby',
        )
        html_doc = f'<template id="HH-Lux-InitialState">{html.escape(json.dumps(detail_state), quote=True)}</template>'
        HHParser()._apply_detail_html(item, html_doc)

        self.assertEqual(item.skills, ['Телефонные переговоры', 'Навыки продаж'])
        self.assertEqual(item.schedule, 'shift')
        self.assertEqual(item.work_format, 'office')
        self.assertIn('Грамотная речь', item.requirements)
        self.assertIn('График работы: 4/2 · 8 ч/день', item.conditions)
        self.assertIn('Офис в Москве', item.conditions)
