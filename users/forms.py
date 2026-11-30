
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import authenticate
from .models import User, Resume, CollegeProfile, CompanyProfile, sync_skills


class RegisterForm(UserCreationForm):
    full_name = forms.CharField(
        label='ФИО',
        max_length=User._meta.get_field('full_name').max_length,
    )
    email = forms.EmailField(
        label='Электронная почта',
        max_length=User._meta.get_field('username').max_length,
        widget=forms.EmailInput(attrs={'autocomplete': 'username'}),
    )
    password1 = forms.CharField(
        label='Пароль',
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
        # help_text='Пароль должен содержать минимум 8 символов.'
    )
    password2 = forms.CharField(
        label='Повторите пароль',
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )
    role = forms.ChoiceField(
        label='Ваша роль',
        choices=User.ROLE_CHOICES
    )
    institution_type = forms.ChoiceField(
        label='Тип учебного заведения',
        choices=CollegeProfile.INSTITUTION_TYPE_CHOICES,
        required=False,
    )
    college_name = forms.CharField(
        label='Название колледжа или вуза',
        max_length=CollegeProfile._meta.get_field('college_name').max_length,
        required=False
    )
    position = forms.CharField(
        label='Ваша должность',
        max_length=CollegeProfile._meta.get_field('position').max_length,
        required=False
    )
    contact_phone = forms.CharField(
        label='Рабочий телефон',
        max_length=CollegeProfile._meta.get_field('contact_phone').max_length,
        required=False
    )
    contact_email = forms.EmailField(
        label='Контактная почта учебного заведения',
        required=False
    )
    class Meta:
        model = User
        fields = ['full_name', 'email', 'role']

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = self.cleaned_data['email']
        if commit:
            user.save()
        return user

    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email__iexact=email).exists() or User.objects.filter(username__iexact=email).exists():
            raise forms.ValidationError('Пользователь с такой почтой уже зарегистрирован.')
        return email.lower()

    def clean(self):
        cleaned_data = super().clean()
        college_fields = ('institution_type', 'college_name', 'position', 'contact_phone', 'contact_email')
        if cleaned_data.get('role') == 'college':
            required_fields = {
                'college_name': 'Укажите название колледжа или вуза.',
                'position': 'Укажите вашу должность.',
                'contact_phone': 'Укажите рабочий телефон.',
                'contact_email': 'Укажите контактную почту учебного заведения.',
            }
            for field, error in required_fields.items():
                if not cleaned_data.get(field):
                    self.add_error(field, error)
        else:
            for field in college_fields:
                self._errors.pop(field, None)
                cleaned_data[field] = ''

        return cleaned_data
    def save_college_profile(self, user):
        return CollegeProfile.objects.create(
            user=user,
            institution_type=self.cleaned_data.get('institution_type') or 'college',
            college_name=self.cleaned_data['college_name'],
            position=self.cleaned_data['position'],
            contact_phone=self.cleaned_data['contact_phone'],
            contact_email=self.cleaned_data['contact_email'],
            status='pending'
        )

class EmailLoginForm(forms.Form):
    email = forms.EmailField(
        label='Электронная почта',
        widget=forms.EmailInput(attrs={'autocomplete': 'username', 'placeholder': 'name@example.com'}),
    )
    password = forms.CharField(
        label='Пароль',
        widget=forms.PasswordInput(attrs={'autocomplete': 'current-password'}),
    )
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = None
    def clean(self):
        cleaned_data = super().clean()
        email = cleaned_data.get('email')
        password = cleaned_data.get('password')
        if email and password:
            users = User.objects.filter(email__iexact=email)
            if users.count() != 1:
                raise forms.ValidationError(
                    'Неверная почта или пароль.'
                )
            self.user = authenticate(
                username=users.first().username,
                password=password
            )
            if self.user is None:
                raise forms.ValidationError(
                    'Неверная почта или пароль.'
                )
        return cleaned_data

class ResumeForm(forms.ModelForm):
    skills = forms.CharField(
        label='Навыки и стек',
        required=False,
        help_text='Перечислите технологии через запятую, например: Python, Django, SQL, Git',
        widget=forms.TextInput(attrs={'placeholder': 'Python, React, PostgreSQL, Git'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.initial.setdefault('skills', ', '.join(self.instance.skills_list()))

    class Meta:
        model = Resume
        fields = [
            'education_level',
            'education',
            'specialty',
            'course',
            'graduation_year',
            'city',
            'direction',
            'experience',
            'about',
            'github_url',
            'telegram',
            'resume_link',
            'looking_for_practice',
        ]
        labels = {
            'education_level': 'Уровень образования',
            'education': 'Учебное заведение',
            'specialty': 'Специальность',
            'course': 'Курс обучения',
            'graduation_year': 'Год окончания',
            'city': 'Город',
            'direction': 'IT-направление',
            'experience': 'Опыт и проекты',
            'about': 'О себе',
            'github_url': 'GitHub / GitLab',
            'telegram': 'Telegram',
            'resume_link': 'Ссылка на резюме',
            'looking_for_practice': 'Ищу производственную / учебную практику',
        }
        help_texts = {
            'telegram': 'Укажите ник в формате @username для быстрой связи',
        }
        widgets = {
            'course': forms.NumberInput(attrs={'min': 1, 'max': 6}),
            'graduation_year': forms.NumberInput(attrs={'min': 2020, 'max': 2040}),
            'github_url': forms.URLInput(attrs={'placeholder': 'https://github.com/username'}),
            'telegram': forms.TextInput(attrs={'placeholder': '@username'}),
            'experience': forms.Textarea(attrs={'rows': 4}),
            'about': forms.Textarea(attrs={'rows': 4}),
        }

    def clean_course(self):
        course = self.cleaned_data.get('course')
        if course is not None and not 1 <= course <= 6:
            raise forms.ValidationError('Курс обучения должен быть от 1 до 6.')
        return course

    def clean_graduation_year(self):
        graduation_year = self.cleaned_data.get('graduation_year')
        if graduation_year is not None and not 2020 <= graduation_year <= 2040:
            raise forms.ValidationError('Укажите корректный год окончания (от 2020 до 2040).')
        return graduation_year

    def clean(self):
        cleaned_data = super().clean()
        if not self.errors and not any(
            cleaned_data.get(field) not in (None, '', False)
            for field in (*self.Meta.fields, 'skills')
        ):
            raise forms.ValidationError('Заполните хотя бы одно поле резюме.')
        return cleaned_data

    def save(self, commit=True):
        obj = super().save(commit=commit)
        if commit:
            sync_skills(obj.skills, self.cleaned_data.get('skills', ''))
        return obj


class CompanyProfileForm(forms.ModelForm):
    tech_stack = forms.CharField(
        label='Основной стек технологий',
        required=False,
        help_text='Через запятую, например: Python, FastAPI, TypeScript, Docker',
        widget=forms.TextInput(attrs={'placeholder': 'Python, Django, React, PostgreSQL'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.initial.setdefault('tech_stack', ', '.join(self.instance.stack_list()))

    class Meta:
        model = CompanyProfile
        fields = [
            'name',
            'city',
            'website',
            'contact_telegram',
            'description',
        ]
        labels = {
            'name': 'Название компании',
            'city': 'Город головного офиса',
            'website': 'Сайт компании',
            'contact_telegram': 'Telegram для связи',
            'description': 'О компании и команде стажёров',
        }
        widgets = {
            'website': forms.URLInput(attrs={'placeholder': 'https://company.ru'}),
            'contact_telegram': forms.TextInput(attrs={'placeholder': '@hr_company'}),
            'description': forms.Textarea(attrs={'rows': 4}),
        }

    def save(self, commit=True):
        obj = super().save(commit=commit)
        if commit:
            sync_skills(obj.tech_stack, self.cleaned_data.get('tech_stack', ''))
        return obj
