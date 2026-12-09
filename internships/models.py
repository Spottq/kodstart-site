from django.conf import settings
from django.db import models

from .specialties import (
    DEPARTMENT_CHOICES,
    SPECIALTY_CHOICES,
    get_department_for_specialty,
)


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
    COURSE_CHOICES = [(course, f'{course}-й курс') for course in range(1, 5)]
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
        ('shift', 'Сменный график'),
    ]
    ORIGIN_CHOICES = [
        ('parsed', 'Автопарсинг'),
        ('college', 'Добавлено колледжем'),
    ]

    company_name = models.CharField(
        max_length=200,
        verbose_name='Компания',
    )
    title = models.CharField(
        max_length=200,
        verbose_name='Название стажировки',
    )
    specialty = models.CharField(
        max_length=20,
        choices=SPECIALTY_CHOICES,
        db_index=True,
        verbose_name='Специальность КМПО',
    )
    department = models.CharField(
        max_length=30,
        choices=DEPARTMENT_CHOICES,
        db_index=True,
        verbose_name='Отделение',
    )
    origin = models.CharField(
        max_length=20,
        choices=ORIGIN_CHOICES,
        default='parsed',
        db_index=True,
        verbose_name='Происхождение',
    )
    source_key = models.CharField(
        max_length=40,
        default='college',
        db_index=True,
        verbose_name='Код источника',
    )
    source_name = models.CharField(
        max_length=100,
        default='Колледж КМПО',
        verbose_name='Источник',
    )
    source_url = models.URLField(
        max_length=1000,
        blank=True,
        verbose_name='Ссылка на сайт-источник',
    )
    external_id = models.CharField(
        max_length=200,
        blank=True,
        db_index=True,
        verbose_name='Внешний ID',
    )
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='created_internships',
        verbose_name='Добавлено пользователем',
    )
    city = models.CharField(
        max_length=100,
        verbose_name='Город',
        blank=True,
    )
    minimum_course = models.PositiveSmallIntegerField(
        choices=COURSE_CHOICES,
        null=True,
        blank=True,
        verbose_name='Минимальный курс обучения',
    )
    skills = models.ManyToManyField(
        'users.Skill',
        blank=True,
        related_name='internships',
        verbose_name='Ключевые навыки',
    )
    salary = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name='Зарплата от',
    )
    salary_to = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name='Зарплата до',
    )
    salary_text = models.CharField(
        max_length=120,
        blank=True,
        verbose_name='Оплата (текст)',
    )
    schedule = models.CharField(
        max_length=20,
        choices=SCHEDULE_CHOICES,
        blank=True,
        default='',
        verbose_name='График работы',
    )
    duration = models.CharField(
        max_length=20,
        choices=DURATION_CHOICES,
        blank=True,
        default='',
        verbose_name='Продолжительность стажировки',
    )
    work_format = models.CharField(
        max_length=20,
        choices=FORMAT_CHOICES,
        blank=True,
        default='',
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
    clicks_count = models.PositiveIntegerField(
        default=0,
        verbose_name='Переходов к отклику',
    )
    is_published = models.BooleanField(default=True, verbose_name='Опубликована')
    requirements = models.TextField(
        blank=True,
        verbose_name='Требования',
    )
    conditions = models.TextField(
        blank=True,
        verbose_name='Описание и условия',
    )
    published_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Дата публикации на источнике',
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата добавления',
    )

    def save(self, *args, **kwargs):
        if self.specialty:
            dept = get_department_for_specialty(self.specialty)
            if dept:
                self.department = dept
        super().save(*args, **kwargs)

    @property
    def company(self):
        return self.company_name

    @property
    def has_external_url(self):
        return bool(self.source_url)

    @property
    def salary_display(self):
        if self.salary and self.salary_to and self.salary_to > self.salary:
            return f'{self.salary:,} – {self.salary_to:,} ₽'.replace(',', '\u00a0')
        if self.salary and self.salary_to and self.salary_to == self.salary:
            return f'{self.salary:,} ₽'.replace(',', '\u00a0')
        if self.salary and self.salary > 0:
            return f'от {self.salary:,} ₽'.replace(',', '\u00a0')
        if self.salary_to and self.salary_to > 0:
            return f'до {self.salary_to:,} ₽'.replace(',', '\u00a0')
        if self.salary_text:
            return self.salary_text
        if self.salary == 0:
            return 'Без оплаты'
        return 'По договорённости'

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
        return f'{self.title} — {self.company_name}'


class PracticeReview(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Ожидает проверки колледжем'),
        ('approved', 'Подтверждено колледжем'),
        ('rejected', 'Отклонено колледжем'),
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
        verbose_name='Колледж',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='Статус проверки',
    )
    comment = models.TextField(
        blank=True,
        verbose_name='Комментарий колледжа',
    )
    documents_available = models.BooleanField(
        default=False,
        verbose_name='Оформляется договор и документы для практики',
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


class ParseRun(models.Model):
    STATUS_CHOICES = [
        ('ok', 'Успешно'),
        ('error', 'Ошибка'),
        ('skipped', 'Пропущено'),
    ]
    source_key = models.CharField(max_length=40, db_index=True, verbose_name='Код источника')
    source_name = models.CharField(max_length=100, verbose_name='Источник')
    started_at = models.DateTimeField(auto_now_add=True, verbose_name='Начало')
    finished_at = models.DateTimeField(null=True, blank=True, verbose_name='Завершение')
    fetched_count = models.PositiveIntegerField(default=0, verbose_name='Найдено на сайте')
    saved_count = models.PositiveIntegerField(default=0, verbose_name='Добавлено новых')
    updated_count = models.PositiveIntegerField(default=0, verbose_name='Обновлено')
    filtered_out_count = models.PositiveIntegerField(default=0, verbose_name='Отсеяно лишних')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ok', verbose_name='Статус')
    error_message = models.TextField(blank=True, verbose_name='Ошибка')

    class Meta:
        ordering = ['-started_at']
        verbose_name = 'Запуск парсера'
        verbose_name_plural = 'Запуски парсера'

    def __str__(self):
        return f'{self.source_name} ({self.get_status_display()}) — +{self.saved_count}'
