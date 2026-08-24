from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('research', '0011_add_rejection_fields'),
    ]

    operations = [
        migrations.AddField(
            model_name='researchpaper',
            name='research_domain',
            field=models.CharField(blank=True, max_length=100, null=True),
        ),
    ]
