from django.conf import settings
from django.db import models


class Internship(models.Model):
    CITY_CHOICES = [
        (city, city)
        for city in (
            'Москва',
            'Санкт-Петербург',
            'Новосибирск',
            'Екатеринбург',
            'Казань',
            'Красноярск',
            'Нижний Новгород',
            'Челябинск',
            'Уфа',
            'Краснодар',
            'Самара',
            'Ростов-на-Дону',
            'Омск',
            'Воронеж',
            'Пермь',
        )
    ]

    LANGUAGE_CHOICES = [
        ('c', 'C'),
        ('cpp', 'C++'),
        ('csharp', 'C#'),
        ('go', 'Go'),
        ('java', 'Java'),
        ('javascript', 'JavaScript'),
        ('kotlin', 'Kotlin'),
        ('php', 'PHP'),
        ('python', 'Python'),
        ('ruby', 'Ruby'),
        ('rust', 'Rust'),
        ('sql', 'SQL'),
        ('swift', 'Swift'),
        ('typescript', 'TypeScript'),
    ]
    COURSE_CHOICES = [(course, f'{course}-й курс') for course in range(1, 7)]
    ENTRY_LEVEL_CHOICES = [
        ('zero', 'Без опыта · учебные проекты'),
        ('pet', 'Есть pet-проекты'),
        ('junior', 'Базовый коммерческий опыт'),
    ]

    DIRECTION_CHOICES = [
        ('frontend', 'Frontend'),
        ('backend', 'Backend'),
        ('fullstack', 'Fullstack'),
        ('python', 'Python'),
        ('java', 'Java'),
        ('qa', 'Тестирование (QA)'),
        ('data', 'Аналитика данных'),
        ('devops', 'DevOps'),
        ('cybersecurity', 'Кибербезопасность'),
    ]
    DURATION_CHOICES = [
        ('1_month', '1 месяц'),
        ('2_months', '2 месяца'),
        ('3_months', '3 месяца'),
        ('6_months', '6 месяцев'),
        ('12_months', '12 месяцев'),
    ]
    FORMAT_CHOICES = [
        ('office', 'Офис'),
        ('remote', 'Удалённо'),
        ('hybrid', 'Гибрид'),
    ]
    SCHEDULE_CHOICES = [
        ('full_time', 'Полный день'),
        ('part_time', 'Неполный день'),
        ('flexible', 'Гибкий график'),
    ]

    company_profile = models.ForeignKey(
        'users.CompanyProfile',
        on_delete=models.CASCADE,
        related_name='internships',
        verbose_name='Компания',
    )
    title = models.CharField(
        max_length=200,
        verbose_name='Название стажировки',
    )
    city = models.CharField(
        max_length=100,
        verbose_name='Город',
        blank=True,
    )
    direction = models.CharField(
        max_length=30,
        choices=DIRECTION_CHOICES,
        verbose_name='Направление подготовки',
    )
    language = models.CharField(
        max_length=20,
        choices=LANGUAGE_CHOICES,
        blank=True,
        verbose_name='Язык программирования',
    )
    minimum_course = models.PositiveSmallIntegerField(
        choices=COURSE_CHOICES,
        null=True,
        blank=True,
        verbose_name='Минимальный курс обучения',
    )
    entry_level = models.CharField(
        max_length=20,
        choices=ENTRY_LEVEL_CHOICES,
        default='zero',
        verbose_name='Уровень входа',
    )
    skills = models.ManyToManyField(
        'users.Skill',
        blank=True,
        related_name='internships',
        verbose_name='Стек и технологии',
    )
    salary = models.PositiveIntegerField(
        verbose_name='Зарплата',
    )
    schedule = models.CharField(
        max_length=20,
        choices=SCHEDULE_CHOICES,
        verbose_name='График работы',
    )
    duration = models.CharField(
        max_length=20,
        choices=DURATION_CHOICES,
        verbose_name='Продолжительность стажировки',
    )
    work_format = models.CharField(
        max_length=20,
        choices=FORMAT_CHOICES,
        verbose_name='Формат работы',
    )
    deadline = models.DateField(
        null=True,
        blank=True,
        verbose_name='Приём откликов до',
    )
    spots_count = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name='Количество мест',
    )
    views_count = models.PositiveIntegerField(
        default=0,
        verbose_name='Просмотры',
    )
    is_published = models.BooleanField(default=True, verbose_name='Опубликована')
    requirements = models.TextField(
        verbose_name='Требования',
    )
    conditions = models.TextField(
        verbose_name='Условия стажировки',
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата публикации',
    )

    @property
    def company(self):
        return self.company_profile.name

    @property
    def employer(self):
        return self.company_profile.user

    @property
    def employer_id(self):
        return self.company_profile.user_id

    @property
    def practice_review_obj(self):
        try:
            return self.practice_review
        except PracticeReview.DoesNotExist:
            return None

    @property
    def practice_available(self):
        return self.practice_review_obj is not None

    @property
    def practice_documents(self):
        review = self.practice_review_obj
        return bool(review and review.documents_available)

    @property
    def practice_status(self):
        review = self.practice_review_obj
        return review.status if review else 'not_required'

    @property
    def practice_comment(self):
        review = self.practice_review_obj
        return review.comment if review else ''

    @property
    def reviewed_by_college(self):
        review = self.practice_review_obj
        return review.college if review else None

    def get_practice_status_display(self):
        review = self.practice_review_obj
        return review.get_status_display() if review else 'Не требует проверки'

    def skills_list(self):
        return [item.name for item in self.skills.all()]

    def __str__(self):
        return f'{self.title} — {self.company_profile.name}'


class PracticeReview(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Ожидает проверки учебным заведением'),
        ('approved', 'Подтверждено учебным заведением'),
        ('rejected', 'Отклонено учебным заведением'),
    ]
    internship = models.OneToOneField(
        Internship,
        on_delete=models.CASCADE,
        related_name='practice_review',
        verbose_name='Стажировка',
    )
    college = models.ForeignKey(
        'users.CollegeProfile',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='practice_reviews',
        verbose_name='Учебное заведение',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='Статус проверки',
    )
    comment = models.TextField(
        blank=True,
        verbose_name='Комментарий учебного заведения',
    )
    documents_available = models.BooleanField(
        default=False,
        verbose_name='Оформляем договор и документы для практики',
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'Практика: {self.internship.title} ({self.get_status_display()})'


class SavedInternship(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='saved_internships',
        verbose_name='Студент',
    )
    internship = models.ForeignKey(
        Internship,
        on_delete=models.CASCADE,
        related_name='saved_by',
        verbose_name='Стажировка',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата сохранения')

    class Meta:
        unique_together = ('user', 'internship')
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.username} — {self.internship.title}'
