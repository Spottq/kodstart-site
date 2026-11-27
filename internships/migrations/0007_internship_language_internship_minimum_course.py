from django.db import migrations, models


def copy_languages_from_directions(apps, schema_editor):
    internship = apps.get_model('internships', 'Internship')
    internship.objects.using(schema_editor.connection.alias).filter(
        direction__in=('python', 'java')
    ).update(language=models.F('direction'))


class Migration(migrations.Migration):
    dependencies = [
        ('internships', '0006_internship_practice_status'),
    ]

    operations = [
        migrations.AddField(
            model_name='internship',
            name='language',
            field=models.CharField(
                blank=True,
                choices=[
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
                ],
                max_length=20,
                verbose_name='Язык программирования',
            ),
        ),
        migrations.AddField(
            model_name='internship',
            name='minimum_course',
            field=models.PositiveSmallIntegerField(
                blank=True,
                choices=[(course, f'{course}-й курс') for course in range(1, 7)],
                null=True,
                verbose_name='Минимальный курс обучения',
            ),
        ),
        migrations.RunPython(copy_languages_from_directions, migrations.RunPython.noop),
    ]
