from django import forms
from .models import Internship

class InternshipForm(forms.ModelForm):
    city = forms.ChoiceField(label='Город', required=False)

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

    class Meta:
        model = Internship
        fields = [
            'title',
            'company',
            'direction',
            'language',
            'city',
            'minimum_course',
            'salary',
            'schedule',
            'duration',
            'work_format',
            'practice_available',
            'requirements',
            'conditions',
        ]
        labels = {
            'title': 'Название стажировки',
            'company': 'Название компании',
            'direction': 'IT-направление',
            'salary': 'Зарплата в месяц',
            'duration': 'Продолжительность',
            'work_format': 'Формат работы',
            'requirements': 'Требования к кандидату',
            'conditions': 'Условия стажировки',
        }
        help_texts = {
            'language': 'Укажите основной язык стажировки.',
            'minimum_course': 'Оставьте пустым, если стажировка подходит студентам любого курса.',
        }
        widgets = {
            'requirements': forms.Textarea(attrs={'rows': 4}),
            'conditions': forms.Textarea(attrs={'rows': 4}),
        }
