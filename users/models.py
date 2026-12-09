import secrets

from django.contrib.auth.models import AbstractUser
from django.db import models

from internships.specialties import SPECIALTY_CHOICES


class User(AbstractUser):
    full_name = models.CharField(
        max_length=150,
        verbose_name='ФИО',
    )
    ROLE_CHOICES = [
        ('applicant', 'Студент'),
        ('college', 'Представитель колледжа'),
    ]
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='applicant',
    )
    preferred_specialty = models.CharField(
        max_length=20,
        choices=SPECIALTY_CHOICES,
        blank=True,
        verbose_name='Моя специальность КМПО',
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
        verbose_name='Представитель колледжа',
    )
    institution_type = models.CharField(
        max_length=20,
        choices=INSTITUTION_TYPE_CHOICES,
        default='college',
        verbose_name='Тип учебного заведения',
    )
    college_name = models.CharField(
        max_length=200,
        verbose_name='Название колледжа',
    )
    position = models.CharField(
        max_length=150,
        verbose_name='Должность',
    )
    contact_phone = models.CharField(
        max_length=30,
        verbose_name='Контактный телефон',
    )
    contact_email = models.EmailField(
        verbose_name='Контактная почта',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='Статус заявки',
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата подачи заявки',
    )

    def __str__(self):
        return f'{self.college_name} — {self.user.full_name or self.user.username}'



class AuthToken(models.Model):
    key = models.CharField(max_length=64, unique=True, db_index=True)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='auth_tokens',
        verbose_name='Пользователь',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    @classmethod
    def issue_for(cls, user: User) -> 'AuthToken':
        return cls.objects.create(key=secrets.token_hex(32), user=user)

    def __str__(self):
        return f'Token({self.user.username})'
