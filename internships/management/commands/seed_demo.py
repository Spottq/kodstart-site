from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django.urls import reverse

from applications.models import Application, Notification
from internships.models import Internship, PracticeReview, SavedInternship
from users.models import CollegeProfile, User, sync_skills


class Command(BaseCommand):
    help = 'Наполняет базу демо-данными для платформы «КМПО Стажировки»'

    def handle(self, *args, **options):
        student, _ = User.objects.get_or_create(
            username='student@kmpo.ru',
            defaults={
                'email': 'student@kmpo.ru',
                'full_name': 'Алексей Смирнов',
                'role': 'applicant',
                'preferred_specialty': '09.02.07',
            },
        )
        student.role = 'applicant'
        if not student.preferred_specialty:
            student.preferred_specialty = '09.02.07'
        student.set_password('demo1234')
        student.save()

        college_user, _ = User.objects.get_or_create(
            username='college@kmpo.ru',
            defaults={
                'email': 'college@kmpo.ru',
                'full_name': 'Елена Волкова',
                'role': 'college',
            },
        )
        college_user.role = 'college'
        college_user.set_password('demo1234')
        college_user.save()

        college_profile, _ = CollegeProfile.objects.update_or_create(
            user=college_user,
            defaults={
                'institution_type': 'college',
                'college_name': 'КМПО РАНХиГС (Москва)',
                'position': 'Руководитель центра карьеры и практики',
                'contact_phone': '+7 (495) 123-45-67',
                'contact_email': 'practice@kmpo.ranepa.ru',
                'status': 'approved',
            },
        )

        college_internships = [
            {
                'title': 'Стажёр Python / веб-разработчик (партнёр КМПО)',
                'company_name': 'Цифровые решения РАНХиГС',
                'specialty': '09.02.07',
                'city': 'Москва',
                'work_format': 'hybrid',
                'schedule': 'part_time',
                'duration': '3_months',
                'minimum_course': 2,
                'salary': 45000,
                'spots_count': 4,
                'deadline': date.today() + timedelta(days=30),
                'source_url': 'https://kmpo.ranepa.ru/',
                'skills_raw': 'Python, Django, PostgreSQL, Git',
                'requirements': 'Знание основ Python и SQL, готовность работать от 20 часов в неделю.',
                'conditions': 'Официальная производственная практика с наставником и оформлением договора КМПО.',
                'practice_comment': 'Засчитывается как производственная практика по специальности 09.02.07.',
            },
            {
                'title': 'Стажёр в отдел бухгалтерского учёта и отчётности',
                'company_name': 'Финансовый центр «Столица»',
                'specialty': '38.02.01',
                'city': 'Москва',
                'work_format': 'office',
                'schedule': 'part_time',
                'duration': '2_months',
                'minimum_course': 2,
                'salary': 35000,
                'spots_count': 3,
                'deadline': date.today() + timedelta(days=25),
                'source_url': '',
                'skills_raw': '1С:Бухгалтерия, Excel, Первичная документация',
                'requirements': 'Понимание основ бухучёта, уверенное владение Excel.',
                'conditions': 'Офис в Москве (м. Текстильщики), для отклика обратитесь к куратору практики КМПО.',
                'practice_comment': 'Договор практики оформляется через учебную часть КМПО.',
            },
            {
                'title': 'Помощник юриста по договорной работе',
                'company_name': 'Правовой департамент «Академия»',
                'specialty': '40.02.04',
                'city': 'Москва',
                'work_format': 'hybrid',
                'schedule': 'flexible',
                'duration': '3_months',
                'minimum_course': 3,
                'salary': 40000,
                'spots_count': 2,
                'deadline': date.today() + timedelta(days=40),
                'source_url': 'https://kmpo.ranepa.ru/',
                'skills_raw': 'КонсультантПлюс, Договорное право, Документооборот',
                'requirements': 'Базовые знания гражданского права, внимательность к документам.',
                'conditions': 'Гибкий график совмещения с учёбой, оформление отчётных документов по практике.',
                'practice_comment': 'Рекомендовано для студентов 3-го курса отделения права.',
            },
            {
                'title': 'Стажёр по транспортной и складской логистике',
                'company_name': 'ТрансЛогистик Групп',
                'specialty': '38.02.03',
                'city': 'Москва',
                'work_format': 'office',
                'schedule': 'full_time',
                'duration': '2_months',
                'minimum_course': 2,
                'salary': 42000,
                'spots_count': 3,
                'deadline': date.today() + timedelta(days=20),
                'source_url': 'https://kmpo.ranepa.ru/',
                'skills_raw': '1С:Управление торговлей, Excel, Логистика',
                'requirements': 'Обучение по профилю 38.02.03, аккуратность при работе с накладными.',
                'conditions': 'Наставник на весь период стажировки, зачёт производственной практики.',
                'practice_comment': 'Подтверждено колледжем КМПО для практики.',
            },
        ]

        created_items = []
        for item_data in college_internships:
            skills_raw = item_data.pop('skills_raw')
            practice_comment = item_data.pop('practice_comment')
            obj, _ = Internship.objects.update_or_create(
                title=item_data['title'],
                origin='college',
                defaults={
                    **item_data,
                    'source_key': 'college',
                    'source_name': 'Колледж КМПО',
                    'added_by': college_user,
                    'is_published': True,
                },
            )
            sync_skills(obj.skills, skills_raw)
            PracticeReview.objects.update_or_create(
                internship=obj,
                defaults={
                    'college': college_profile,
                    'status': 'approved',
                    'documents_available': True,
                    'comment': practice_comment,
                },
            )
            created_items.append(obj)

        SavedInternship.objects.get_or_create(user=student, internship=created_items[0])
        Application.objects.get_or_create(
            applicant=student,
            internship=created_items[0],
            defaults={'status': 'clicked'},
        )
        Notification.objects.get_or_create(
            user=student,
            message='Добро пожаловать в КМПО Стажировки! Появились новые стажировки по специальности 09.02.07.',
            defaults={'link': reverse('internship_detail', args=[created_items[0].id])},
        )

        self.stdout.write(self.style.SUCCESS('Демо-данные КМПО Стажировки успешно созданы!'))
