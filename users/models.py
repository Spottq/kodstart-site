from django.db import models
from django.contrib.auth.models import AbstractUser

class User(AbstractUser):
    full_name = models.CharField(
        max_length=150,
        verbose_name='ФИО'
    )
    ROLE_CHOICES = [
        ('applicant', 'Соискатель'),
        ('employer', 'Работодатель'),
        ('college', 'Представитель колледжа / вуза'),
    ]
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='applicant',
    )

class Skill(models.Model):
    name = models.CharField(max_length=60, unique=True, verbose_name='Навык')

    class Meta:
        ordering = ['name']
        verbose_name = 'Навык'
        verbose_name_plural = 'Навыки'

    def __str__(self):
        return self.name


def sync_skills(m2m_manager, raw_text: str):
    names = []
    seen = set()
    for part in (raw_text or '').split(','):
        cleaned = part.strip()
        if cleaned and cleaned.casefold() not in seen:
            seen.add(cleaned.casefold())
            names.append(cleaned[:60])
    skill_objs = []
    for name in names:
        existing = Skill.objects.filter(name__iexact=name).first()
        if existing is None:
            existing = Skill.objects.create(name=name)
        skill_objs.append(existing)
    m2m_manager.set(skill_objs)


class Resume(models.Model):
    EDUCATION_LEVEL_CHOICES = [
        ('college', 'Колледж / техникум (СПО)'),
        ('bachelor', 'ВУЗ · Бакалавриат'),
        ('specialist', 'ВУЗ · Специалитет'),
        ('master', 'ВУЗ · Магистратура'),
    ]
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='resume',
        verbose_name='Соискатель'
    )
    education_level = models.CharField(
        max_length=20,
        choices=EDUCATION_LEVEL_CHOICES,
        blank=True,
        verbose_name='Уровень образования',
    )
    education = models.CharField(
        max_length=200,
        verbose_name='Учебное заведение',
        blank=True
    )
    specialty = models.CharField(
        max_length=200,
        verbose_name='Специальность',
        blank=True
    )
    course = models.PositiveSmallIntegerField(
        verbose_name='Курс обучения',
        null=True,
        blank=True
    )
    graduation_year = models.PositiveSmallIntegerField(
        verbose_name='Год окончания',
        null=True,
        blank=True
    )
    city = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='Город',
    )
    direction = models.CharField(
        max_length=100,
        verbose_name='IT-направление',
        blank=True
    )
    skills = models.ManyToManyField(
        Skill,
        blank=True,
        related_name='resumes',
        verbose_name='Навыки и стек',
    )
    experience = models.TextField(
        verbose_name='Опыт и проекты',
        blank=True
    )
    about = models.TextField(
        verbose_name='О себе',
        blank=True
    )
    github_url = models.URLField(
        blank=True,
        verbose_name='GitHub / GitLab',
    )
    telegram = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='Telegram',
    )
    looking_for_practice = models.BooleanField(
        default=False,
        verbose_name='Ищу производственную практику',
    )
    resume_link = models.URLField(
        verbose_name='Ссылка на резюме',
        blank=True
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='Последнее обновление'
    )

    def skills_list(self):
        return [item.name for item in self.skills.all()]

    def __str__(self):
        return f'Резюме: {self.user.full_name or self.user.username}'


class CollegeProfile(models.Model):
    INSTITUTION_TYPE_CHOICES = [
        ('college', 'Колледж / техникум (СПО)'),
        ('university', 'ВУЗ (университет / институт)'),
    ]
    STATUS_CHOICES = [
        ('pending', 'Ожидает проверки'),
        ('approved', 'Подтверждён'),
        ('rejected', 'Отклонён'),
    ]
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='college_profile',
        verbose_name='Представитель учебного заведения'
    )
    institution_type = models.CharField(
        max_length=20,
        choices=INSTITUTION_TYPE_CHOICES,
        default='college',
        verbose_name='Тип учебного заведения',
    )
    college_name = models.CharField(
        max_length=200,
        verbose_name='Название колледжа / вуза'
    )
    position = models.CharField(
        max_length=150,
        verbose_name='Должность'
    )
    contact_phone = models.CharField(
        max_length=30,
        verbose_name='Контактный телефон'
    )
    contact_email = models.EmailField(
        verbose_name='Контактная почта'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='Статус заявки'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата подачи заявки'
    )

    def __str__(self):
        return f'{self.college_name} — {self.user.full_name or self.user.username}'


class CompanyProfile(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='company_profiles',
        verbose_name='Работодатель',
    )
    name = models.CharField(
        max_length=150,
        verbose_name='Название компании',
    )
    description = models.TextField(
        blank=True,
        verbose_name='О компании',
    )
    tech_stack = models.ManyToManyField(
        Skill,
        blank=True,
        related_name='companies',
        verbose_name='Стек технологий',
    )
    website = models.URLField(
        blank=True,
        verbose_name='Сайт компании',
    )
    city = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='Город',
    )
    contact_telegram = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='Telegram для связи',
    )
    is_verified = models.BooleanField(
        default=False,
        verbose_name='Проверенный работодатель',
    )
    updated_at = models.DateTimeField(auto_now=True)

    def stack_list(self):
        return [item.name for item in self.tech_stack.all()]

    def __str__(self):
        return self.name