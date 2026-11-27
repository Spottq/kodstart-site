
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import authenticate
from .models import User, Resume, CollegeProfile


class RegisterForm(UserCreationForm):
    full_name = forms.CharField(label='ФИО')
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
    college_name = forms.CharField(
        label='Название колледжа',
        required=False
    )
    position = forms.CharField(
        label='Ваша должность',
        required=False
    )
    contact_phone = forms.CharField(
        label='Рабочий телефон',
        required=False
    )
    contact_email = forms.EmailField(
        label='Контактная почта колледжа',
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
        if cleaned_data.get('role') == 'college':
            required_fields = {
                'college_name': 'Укажите название колледжа.',
                'position': 'Укажите вашу должность.',
                'contact_phone': 'Укажите рабочий телефон.',
                'contact_email': 'Укажите контактную почту колледжа.',
            }
            for field, error in required_fields.items():
                if not cleaned_data.get(field):
                    self.add_error(field, error)

        return cleaned_data
    def save_college_profile(self, user):
        return CollegeProfile.objects.create(
            user=user,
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
    class Meta:
        model = Resume
        fields = [
            'education',
            'specialty',
            'course',
            'graduation_year',
            'direction',
            'experience',
            'about',
            'resume_link',
        ]
        labels = {
            'education': 'Учебное заведение',
            'specialty': 'Специальность',
            'course': 'Курс обучения',
            'graduation_year': 'Год окончания',
            'direction': 'IT-направление',
            'experience': 'Опыт и проекты',
            'about': 'О себе',
            'resume_link': 'Ссылка на резюме',
        }
        widgets = {
            'experience': forms.Textarea(attrs={'rows': 4}),
            'about': forms.Textarea(attrs={'rows': 4}),
        }
