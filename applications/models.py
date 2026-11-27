from django.db import models
from django.conf import settings
from internships.models import Internship

class Application(models.Model):
    STATUS_CHOICES = [
        ('pending', 'На рассмотрении'),
        ('interview', 'Приглашён на собеседование'),
        ('accepted', 'Принят'),
        ('rejected', 'Отклонён'),
    ]
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='applications',
        verbose_name='Соискатель'
    )
    internship = models.ForeignKey(
        Internship,
        on_delete=models.CASCADE,
        related_name='applications',
        verbose_name='Стажировка'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='Статус отклика'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата отклика'
    )
    class Meta:
        unique_together = ('applicant', 'internship')
        ordering = ['-created_at']
    def __str__(self):
        return f'{self.applicant.full_name} — {self.internship.title}'

class Notification(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name='Получатель'
    )
    message = models.TextField(
        verbose_name='Текст уведомления'
    )
    link = models.CharField(
        max_length=255,
        blank=True,
        verbose_name='Ссылка'
    )
    is_read = models.BooleanField(
        default=False,
        verbose_name='Прочитано'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания'
    )
    def __str__(self):
        return f'Уведомление для {self.user.full_name}'