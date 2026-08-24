from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('research', '0003_researchpaper_ai_summary_researchpaper_keywords_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='researchpaper',
            name='category',
            field=models.CharField(choices=[('ai_ml', 'AI/ML'), ('biotech', 'Biotechnology'), ('engineering', 'Engineering'), ('social_sciences', 'Social Sciences'), ('other', 'Other')], default='other', max_length=20),
        ),
        migrations.AddField(
            model_name='researchpaper',
            name='duration_months',
            field=models.PositiveIntegerField(default=12, help_text='Expected project duration'),
        ),
        migrations.AddField(
            model_name='researchpaper',
            name='supervisor_email',
            field=models.EmailField(blank=True, max_length=254),
        ),
        migrations.AddField(
            model_name='researchpaper',
            name='supervisor_signature',
            field=models.FileField(blank=True, help_text='Supervisor approval scan', upload_to='signatures/'),
        ),
    ]
