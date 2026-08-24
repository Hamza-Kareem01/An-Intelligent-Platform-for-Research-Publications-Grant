import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('research', '0012_researchpaper_research_domain'),
    ]

    operations = [
        migrations.AddField(
            model_name='researchpaper',
            name='is_suspicious',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='researchpaper',
            name='similar_paper',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='similar_submissions', to='research.researchpaper'),
        ),
        migrations.AddField(
            model_name='researchpaper',
            name='similarity_score',
            field=models.FloatField(blank=True, null=True),
        ),
    ]
