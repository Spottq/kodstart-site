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
        ('college', 'Представитель колледжа'),
    ]
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='applicant',
    )

class Resume(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='resume',
        verbose_name='Соискатель'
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
    direction = models.CharField(
        max_length=100,
        verbose_name='IT-направление',
        blank=True
    )
    experience = models.TextField(
        verbose_name='Опыт и проекты',
        blank=True
    )
    about = models.TextField(
        verbose_name='О себе',
        blank=True
    )
    resume_link = models.URLField(
        verbose_name='Ссылка на резюме',
        blank=True
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='Последнее обновление'
    )
    def __str__(self):
        return f'Резюме: {self.user.full_name}'


class CollegeProfile(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Ожидает проверки'),
        ('approved', 'Подтверждён'),
        ('rejected', 'Отклонён'),
    ]
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='college_profile',
        verbose_name='Представитель колледжа'
    )
    college_name = models.CharField(
        max_length=200,
        verbose_name='Название колледжа'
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
        verbose_name='Контактная почта колледжа'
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
        return f'{self.college_name} — {self.user.full_name}'