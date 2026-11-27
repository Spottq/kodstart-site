from django.db import models
from django.conf import settings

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
    COURSE_CHOICES = [(course, f'{course}-й курс') for course in range(1, 5)]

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
    title = models.CharField(
        max_length=200,
        verbose_name='Название стажировки'
    )
    city = models.CharField(
        max_length=100,
        verbose_name='Город',
        blank=True
    )
    company = models.CharField(
        max_length=150,
        verbose_name='Название компании'
    )
    direction = models.CharField(
        max_length=30,
        choices=DIRECTION_CHOICES,
        verbose_name='Направление подготовки'
    )
    language = models.CharField(
        max_length=20,
        choices=LANGUAGE_CHOICES,
        blank=True,
        verbose_name='Язык программирования',
    )
    minimum_course = models.PositiveSmallIntegerField(
        choices=[*COURSE_CHOICES, (5, '5-й курс'), (6, '6-й курс')],
        null=True,
        blank=True,
        verbose_name='Минимальный курс обучения',
    )
    salary = models.PositiveIntegerField(
        verbose_name='Зарплата'
    )
    schedule = models.CharField(
        max_length=20,
        choices=SCHEDULE_CHOICES,
        verbose_name='График работы'
    )
    duration = models.CharField(
        max_length=20,
        choices=DURATION_CHOICES,
        verbose_name='Продолжительность стажировки'
    )
    work_format = models.CharField(
        max_length=20,
        choices=FORMAT_CHOICES,
        verbose_name='Формат работы'
    )
    practice_available = models.BooleanField(
        default=False,
        verbose_name='Подходит для производственной практики'
    )
    is_published = models.BooleanField(default=True, verbose_name='Опубликована')
    PRACTISE_STATUS_CHOICES = [
        ('not_required','Не требует проверки'),
        ('pending','Ожидает проверки колледжем'),
        ('approved','Подтверждено колледжем'),
        ('rejected','Отклонено колледжем'),
    ]
    practice_status = models.CharField(
        max_length=20,
        choices=PRACTISE_STATUS_CHOICES,
        default='not_required',
        verbose_name='Статус проверки практики'
    )
    requirements = models.TextField(
        verbose_name='Требования'
    )
    conditions = models.TextField(
        verbose_name='Условия стажировки'
    )
    employer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='internships',
        verbose_name='Работодатель'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата публикации'
    )
    def save(self, *args, **kwargs):
        if self.practice_available and self.practice_status == 'not_required':
            self.practice_status = 'pending'
        elif not self.practice_available:
            self.practice_status = 'not_required'
        super().save(*args, **kwargs)
    def __str__(self):
        return f'{self.title} — {self.company}'
