from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('internships', '0007_internship_language_internship_minimum_course')]

    operations = [
        migrations.AddField(
            model_name='internship',
            name='is_published',
            field=models.BooleanField(default=True, verbose_name='Опубликована'),
        ),
    ]
