from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('research', '0004_researchpaper_category_researchpaper_duration_months_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='researchpaper',
            name='supporters_count',
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddField(
            model_name='researchpaper',
            name='total_donated',
            field=models.DecimalField(decimal_places=2, default=0.0, max_digits=12),
        ),
        migrations.AlterField(
            model_name='researchpaper',
            name='duration_months',
            field=models.PositiveIntegerField(default=12),
        ),
        migrations.AlterField(
            model_name='researchpaper',
            name='supervisor_signature',
            field=models.FileField(blank=True, upload_to='signatures/'),
        ),
    ]
