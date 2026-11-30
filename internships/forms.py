from django import forms
from users.models import CompanyProfile, sync_skills
from .models import Internship, PracticeReview


class InternshipForm(forms.ModelForm):
    company = forms.CharField(
        label='Название компании',
        max_length=CompanyProfile._meta.get_field('name').max_length,
    )
    skills = forms.CharField(
        label='Стек и технологии',
        required=False,
        help_text='Технологии через запятую, например: Python, Django, Git, Docker',
        widget=forms.TextInput(attrs={'placeholder': 'Python, Django, PostgreSQL, Git'}),
    )
    city = forms.ChoiceField(label='Город', required=False)
    practice_available = forms.BooleanField(
        label='Подходит для производственной практики',
        required=False,
    )
    practice_documents = forms.BooleanField(
        label='Оформляем договор и документы для практики',
        required=False,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        city_choices = [('', 'Город не указан'), *Internship.CITY_CHOICES]
        saved_city = self.instance.city
        if saved_city and (saved_city, saved_city) not in city_choices:
            city_choices.append((saved_city, saved_city))
        self.fields['city'].choices = city_choices

        minimum_course = self.fields['minimum_course']
        allowed_courses = {value for value, _ in Internship.COURSE_CHOICES}
        minimum_course.choices = [
            (value, label)
            for value, label in minimum_course.choices
            if value == '' or value in allowed_courses or value == self.instance.minimum_course
        ]

        if self.instance and self.instance.pk:
            self.initial.setdefault('company', self.instance.company)
            self.initial.setdefault('skills', ', '.join(self.instance.skills_list()))
            self.initial.setdefault('practice_available', self.instance.practice_available)
            self.initial.setdefault('practice_documents', self.instance.practice_documents)

    class Meta:
        model = Internship
        fields = [
            'title',
            'direction',
            'language',
            'entry_level',
            'city',
            'minimum_course',
            'salary',
            'schedule',
            'duration',
            'work_format',
            'deadline',
            'spots_count',
            'requirements',
            'conditions',
        ]
        labels = {
            'title': 'Название стажировки',
            'direction': 'IT-направление',
            'entry_level': 'Уровень подготовки',
            'salary': 'Зарплата в месяц (0 — без оплаты)',
            'duration': 'Продолжительность',
            'work_format': 'Формат работы',
            'deadline': 'Приём откликов до',
            'spots_count': 'Количество мест',
            'requirements': 'Требования к кандидату',
            'conditions': 'Условия стажировки',
        }
        help_texts = {
            'language': 'Укажите основной язык стажировки.',
            'minimum_course': 'Оставьте пустым, если стажировка подходит студентам любого курса.',
        }
        widgets = {
            'deadline': forms.DateInput(attrs={'type': 'date'}),
            'spots_count': forms.NumberInput(attrs={'min': 1, 'max': 100}),
            'requirements': forms.Textarea(attrs={'rows': 4}),
            'conditions': forms.Textarea(attrs={'rows': 4}),
        }

    def save(self, commit=True, employer=None):
        internship = super().save(commit=False)
        company_name = self.cleaned_data['company'].strip()
        if employer is not None:
            company_profile = CompanyProfile.objects.filter(
                user=employer, name__iexact=company_name
            ).first()
            if company_profile is None:
                company_profile = CompanyProfile.objects.filter(user=employer).first()
                if company_profile is None:
                    company_profile = CompanyProfile.objects.create(
                        user=employer,
                        name=company_name,
                        city=self.cleaned_data.get('city', ''),
                    )
                elif company_profile.name != company_name:
                    company_profile = CompanyProfile.objects.create(
                        user=employer,
                        name=company_name,
                        city=self.cleaned_data.get('city', ''),
                    )
            internship.company_profile = company_profile
        elif internship.company_profile_id and internship.company_profile.name != company_name:
            company_profile = CompanyProfile.objects.filter(
                user=internship.company_profile.user, name__iexact=company_name
            ).first()
            if company_profile is None:
                company_profile = CompanyProfile.objects.create(
                    user=internship.company_profile.user,
                    name=company_name,
                    city=self.cleaned_data.get('city', ''),
                )
            internship.company_profile = company_profile

        if commit:
            internship.save()
            sync_skills(internship.skills, self.cleaned_data.get('skills', ''))
            practice_available = self.cleaned_data.get('practice_available', False)
            practice_documents = self.cleaned_data.get('practice_documents', False)
            existing_review = internship.practice_review_obj
            if practice_available:
                if existing_review is None:
                    PracticeReview.objects.create(
                        internship=internship,
                        documents_available=practice_documents,
                    )
                else:
                    existing_review.documents_available = practice_documents
                    if existing_review.status == 'rejected':
                        existing_review.status = 'pending'
                        existing_review.comment = ''
                    existing_review.save()
            elif existing_review is not None:
                existing_review.delete()
        return internship
