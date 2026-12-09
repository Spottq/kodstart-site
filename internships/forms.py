from django import forms

from users.models import CollegeProfile, sync_skills

from .models import Internship, PracticeReview
from .specialties import SPECIALTY_GROUPS


class InternshipForm(forms.ModelForm):
    skills = forms.CharField(
        label='Ключевые навыки',
        required=False,
        help_text='Через запятую, например: Python, 1С, Excel, Документооборот',
        widget=forms.TextInput(attrs={'placeholder': 'Python, SQL, Excel, 1С'}),
    )
    city = forms.ChoiceField(label='Город', required=False)
    practice_approved = forms.BooleanField(
        label='Подтверждено для производственной практики КМПО',
        required=False,
    )
    practice_documents = forms.BooleanField(
        label='Оформляется договор и документы для практики',
        required=False,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['specialty'].choices = [
            ('', 'Выберите специальность КМПО'),
            *SPECIALTY_GROUPS,
        ]
        city_choices = [('', 'Город не указан'), *Internship.CITY_CHOICES]
        saved_city = self.instance.city if self.instance else ''
        if saved_city and (saved_city, saved_city) not in city_choices:
            city_choices.append((saved_city, saved_city))
        self.fields['city'].choices = city_choices

        self.fields['work_format'].choices = [('', 'Не указан'), *Internship.FORMAT_CHOICES]
        self.fields['schedule'].choices = [('', 'Не указан'), *Internship.SCHEDULE_CHOICES]
        self.fields['duration'].choices = [('', 'Не указана'), *Internship.DURATION_CHOICES]

        minimum_course = self.fields['minimum_course']
        allowed_courses = {value for value, _ in Internship.COURSE_CHOICES}
        minimum_course.choices = [
            (value, label)
            for value, label in minimum_course.choices
            if value == '' or value in allowed_courses or (self.instance and value == self.instance.minimum_course)
        ]

        if self.instance and self.instance.pk:
            self.initial.setdefault('skills', ', '.join(self.instance.skills_list()))
            self.initial.setdefault('practice_approved', self.instance.practice_status == 'approved')
            self.initial.setdefault('practice_documents', self.instance.practice_documents)
        else:
            self.initial.setdefault('city', 'Москва')
            self.initial.setdefault('source_name', 'Колледж КМПО')

    class Meta:
        model = Internship
        fields = [
            'title',
            'company_name',
            'specialty',
            'source_url',
            'source_name',
            'city',
            'minimum_course',
            'salary',
            'salary_to',
            'work_format',
            'schedule',
            'duration',
            'deadline',
            'spots_count',
            'requirements',
            'conditions',
        ]
        labels = {
            'title': 'Название стажировки / практики',
            'company_name': 'Компания / организация',
            'specialty': 'Специальность КМПО РАНХиГС',
            'source_url': 'Ссылка на сайт отклика (необязательно для вакансий от колледжа)',
            'source_name': 'Название источника',
            'minimum_course': 'Минимальный курс (1–4)',
            'salary': 'Зарплата от (₽, 0 — без оплаты)',
            'salary_to': 'Зарплата до (₽, необязательно)',
            'work_format': 'Формат работы',
            'schedule': 'График работы',
            'duration': 'Продолжительность',
            'deadline': 'Приём откликов до',
            'spots_count': 'Количество мест',
            'requirements': 'Требования к студенту',
            'conditions': 'Условия стажировки и контакты для отклика',
        }
        widgets = {
            'source_url': forms.URLInput(attrs={'placeholder': 'https://...'}),
            'deadline': forms.DateInput(attrs={'type': 'date'}),
            'spots_count': forms.NumberInput(attrs={'min': 1, 'max': 100}),
            'requirements': forms.Textarea(attrs={'rows': 4}),
            'conditions': forms.Textarea(attrs={'rows': 4}),
        }

    def save(self, commit=True, college_user=None):
        internship = super().save(commit=False)
        if not internship.pk:
            internship.origin = 'college'
            internship.source_key = 'college'
            if college_user is not None:
                internship.added_by = college_user
        if not internship.source_name:
            internship.source_name = 'Колледж КМПО'

        if commit:
            internship.save()
            sync_skills(internship.skills, self.cleaned_data.get('skills', ''))
            practice_approved = self.cleaned_data.get('practice_approved', False)
            practice_documents = self.cleaned_data.get('practice_documents', False)
            existing_review = internship.practice_review_obj
            college_profile = (
                CollegeProfile.objects.filter(user=college_user, status='approved').first()
                if college_user is not None
                else None
            )
            if practice_approved:
                if existing_review is None:
                    PracticeReview.objects.create(
                        internship=internship,
                        college=college_profile,
                        status='approved',
                        documents_available=practice_documents,
                    )
                else:
                    existing_review.status = 'approved'
                    existing_review.documents_available = practice_documents
                    if college_profile is not None:
                        existing_review.college = college_profile
                    existing_review.save()
            elif existing_review is not None and not practice_documents:
                existing_review.delete()
        return internship
