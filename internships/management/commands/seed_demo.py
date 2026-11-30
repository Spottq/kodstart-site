from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django.urls import reverse

from applications.models import Application, Notification
from internships.models import Internship, PracticeReview, SavedInternship
from users.models import CollegeProfile, CompanyProfile, Resume, User, sync_skills


class Command(BaseCommand):
    help = 'Наполняет базу демо-данными для превью платформы «КодСтарт» (3НФ)'

    def handle(self, *args, **options):
        student, _ = User.objects.get_or_create(
            username='student@kodstart.ru',
            defaults={
                'email': 'student@kodstart.ru',
                'full_name': 'Алексей Смирнов',
                'role': 'applicant',
            },
        )
        student.set_password('demo1234')
        student.save()

        student_resume, _ = Resume.objects.update_or_create(
            user=student,
            defaults={
                'education_level': 'college',
                'education': 'Московский колледж информационных технологий',
                'specialty': '09.02.07 Информационные системы и программирование',
                'course': 3,
                'graduation_year': 2027,
                'city': 'Москва',
                'direction': 'Backend',
                'experience': 'Учебный трекер задач на Django + REST API, Telegram-бот для расписания пар.',
                'about': 'Ищу летнюю/осеннюю стажировку с возможностью зачесть производственную практику.',
                'github_url': 'https://github.com/demo-student',
                'telegram': '@alex_smirnov_dev',
                'looking_for_practice': True,
            },
        )
        sync_skills(student_resume.skills, 'Python, Django, PostgreSQL, Git, Docker')

        employer, _ = User.objects.get_or_create(
            username='hr@kodstart.ru',
            defaults={
                'email': 'hr@kodstart.ru',
                'full_name': 'Мария Соколова',
                'role': 'employer',
            },
        )
        employer.set_password('demo1234')
        employer.save()

        company_profile, _ = CompanyProfile.objects.update_or_create(
            user=employer,
            name='Северный код',
            defaults={
                'description': 'Разрабатываем облачные сервисы и внутренние платформы. Ежегодно берём студентов колледжей и вузов на стажировки с наставником и оформляем производственную практику.',
                'website': 'https://severny-kod.example.ru',
                'city': 'Москва',
                'contact_telegram': '@severny_hr',
                'is_verified': True,
            },
        )
        sync_skills(company_profile.tech_stack, 'Python, Django, FastAPI, TypeScript, React, PostgreSQL, Docker')

        college_user, _ = User.objects.get_or_create(
            username='college@kodstart.ru',
            defaults={
                'email': 'college@kodstart.ru',
                'full_name': 'Елена Волкова',
                'role': 'college',
            },
        )
        college_user.set_password('demo1234')
        college_user.save()

        college_profile, _ = CollegeProfile.objects.update_or_create(
            user=college_user,
            defaults={
                'institution_type': 'college',
                'college_name': 'Московский колледж информационных технологий',
                'position': 'Руководитель производственной практики',
                'contact_phone': '+7 (495) 123-45-67',
                'contact_email': 'practice@mkit.example.ru',
                'status': 'approved',
            },
        )

        demo_internships = [
            {
                'title': 'Стажёр Python / Django-разработчик',
                'city': 'Москва',
                'direction': 'backend',
                'language': 'python',
                'minimum_course': 2,
                'entry_level': 'zero',
                'skills_raw': 'Python, Django, PostgreSQL, Git',
                'salary': 55000,
                'schedule': 'part_time',
                'duration': '3_months',
                'work_format': 'hybrid',
                'spots_count': 4,
                'deadline': date.today() + timedelta(days=30),
                'views_count': 142,
                'requirements': 'Базовое знание Python, понимание ООП и SQL, учебные проекты на GitHub.',
                'conditions': 'Наставник из команды, гибкий график от 25 часов в неделю, оформление договора на практику.',
                'practice': ('approved', True, 'Подходит для производственной практики по ПМ.02 и ПМ.05.', college_profile),
            },
            {
                'title': 'Frontend-стажёр (React / TypeScript)',
                'city': 'Санкт-Петербург',
                'direction': 'frontend',
                'language': 'typescript',
                'minimum_course': 2,
                'entry_level': 'pet',
                'skills_raw': 'TypeScript, React, HTML, CSS, Git',
                'salary': 50000,
                'schedule': 'flexible',
                'duration': '3_months',
                'work_format': 'remote',
                'spots_count': 3,
                'deadline': date.today() + timedelta(days=45),
                'views_count': 96,
                'requirements': 'Опыт вёрстки, знание JavaScript/TypeScript и базовый React.',
                'conditions': 'Полностью удалённо, код-ревью каждую неделю, возможность остаться в штате.',
                'practice': ('pending', True, '', None),
            },
            {
                'title': 'Стажёр QA-инженер (автотесты)',
                'city': 'Казань',
                'direction': 'qa',
                'language': 'python',
                'minimum_course': 1,
                'entry_level': 'zero',
                'skills_raw': 'Pytest, Postman, SQL, Git',
                'salary': 0,
                'schedule': 'part_time',
                'duration': '2_months',
                'work_format': 'remote',
                'spots_count': 2,
                'deadline': date.today() + timedelta(days=20),
                'views_count': 64,
                'requirements': 'Внимательность, понимание клиент-серверной архитектуры, базовый Python.',
                'conditions': 'Учебная стажировка с реальными задачами и рекомендательным письмом.',
                'practice': ('rejected', False, 'Укажите, пожалуйста, программу наставничества и возможность заключения договора с колледжем.', college_profile),
            },
        ]

        created_internships = []
        for data in demo_internships:
            skills_raw = data.pop('skills_raw')
            p_status, p_docs, p_comment, p_college = data.pop('practice')
            obj, _ = Internship.objects.update_or_create(
                title=data['title'],
                company_profile=company_profile,
                defaults=data,
            )
            sync_skills(obj.skills, skills_raw)
            PracticeReview.objects.update_or_create(
                internship=obj,
                defaults={
                    'status': p_status,
                    'documents_available': p_docs,
                    'comment': p_comment,
                    'college': p_college,
                },
            )
            created_internships.append(obj)

        demo_stack_map = {
            'backend': 'Python, SQL, Git, Docker',
            'frontend': 'TypeScript, React, CSS, Git',
            'fullstack': 'TypeScript, Node.js, PostgreSQL',
            'qa': 'TestRail, Postman, SQL, Pytest',
            'data': 'Python, SQL, Pandas, PowerBI',
            'devops': 'Linux, Docker, CI/CD, Go',
        }
        for item in Internship.objects.prefetch_related('skills'):
            if not item.skills.exists():
                sync_skills(item.skills, demo_stack_map.get(item.direction, 'Git, SQL'))
            if item.views_count == 0:
                item.views_count = 35
                item.save(update_fields=['views_count'])

        extra_students = [
            (
                'ivanov@itmo.example.ru',
                'Иван Петров',
                {
                    'education_level': 'bachelor',
                    'education': 'Университет ИТМО',
                    'specialty': 'Программная инженерия',
                    'course': 4,
                    'graduation_year': 2027,
                    'city': 'Санкт-Петербург',
                    'direction': 'Frontend',
                    'experience': 'Победитель студенческого хакатона, пет-проект на React.',
                    'telegram': '@ivan_itmo',
                    'looking_for_practice': True,
                },
                'TypeScript, React, Next.js, Git',
                created_internships[1],
                'interview',
                'Добрый день! Хочу пройти у вас преддипломную практику и развиваться во Frontend.',
                'Приглашаем на технический созвон в четверг в 16:00.',
            ),
            (
                'kuznetsova@bmstu.example.ru',
                'Анна Кузнецова',
                {
                    'education_level': 'master',
                    'education': 'МГТУ им. Н.Э. Баумана',
                    'specialty': 'Информатика и вычислительная техника',
                    'course': 5,
                    'graduation_year': 2027,
                    'city': 'Москва',
                    'direction': 'Backend',
                    'experience': 'Микросервис уведомлений на FastAPI и PostgreSQL.',
                    'telegram': '@anna_dev_msk',
                    'looking_for_practice': False,
                },
                'Python, Django, FastAPI, Redis, Docker',
                created_internships[0],
                'test_task',
                'Здравствуйте! Есть опыт с Django и FastAPI, готова выполнить тестовое задание.',
                'Отправили ссылку на небольшое тестовое задание по Django REST.',
            ),
        ]

        for email, full_name, resume_data, skills_raw, target_internship, status, cover, feedback in extra_students:
            u, _ = User.objects.get_or_create(
                username=email,
                defaults={'email': email, 'full_name': full_name, 'role': 'applicant'},
            )
            u.set_password('demo1234')
            u.save()
            r, _ = Resume.objects.update_or_create(user=u, defaults=resume_data)
            sync_skills(r.skills, skills_raw)
            Application.objects.update_or_create(
                applicant=u,
                internship=target_internship,
                defaults={
                    'status': status,
                    'cover_letter': cover,
                    'for_practice': resume_data['looking_for_practice'],
                    'employer_feedback': feedback,
                    'is_viewed_by_employer': False,
                },
            )

        SavedInternship.objects.get_or_create(user=student, internship=created_internships[0])
        Notification.objects.get_or_create(
            user=student,
            message='Добро пожаловать в КодСтарт! Посмотрите стажировку «Стажёр Python / Django-разработчик» с подтверждённой практикой.',
            defaults={'link': reverse('internship_detail', args=[created_internships[0].id])},
        )

        self.stdout.write(self.style.SUCCESS('Демо-данные успешно обновлены под 3НФ!'))
