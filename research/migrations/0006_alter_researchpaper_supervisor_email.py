from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('research', '0005_researchpaper_supporters_count_and_more'),
    ]

    operations = [
        migrations.AlterField(
            model_name='researchpaper',
            name='supervisor_email',
            field=models.EmailField(max_length=254),
        ),
    ]
