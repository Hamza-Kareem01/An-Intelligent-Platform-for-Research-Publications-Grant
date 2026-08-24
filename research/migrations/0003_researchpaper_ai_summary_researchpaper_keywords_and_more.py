from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('research', '0002_researchpaper_current_funding'),
    ]

    operations = [
        migrations.AddField(
            model_name='researchpaper',
            name='ai_summary',
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='researchpaper',
            name='keywords',
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name='researchpaper',
            name='current_funding',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=10),
        ),
    ]
