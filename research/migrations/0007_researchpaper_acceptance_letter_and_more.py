import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('research', '0006_alter_researchpaper_supervisor_email'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='researchpaper',
            name='acceptance_letter',
            field=models.FileField(blank=True, null=True, upload_to='acceptance_letters/'),
        ),
        migrations.AddField(
            model_name='researchpaper',
            name='publisher_name',
            field=models.CharField(blank=True, max_length=255, null=True),
        ),
        migrations.AddField(
            model_name='researchpaper',
            name='publisher_verified',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='researchpaper',
            name='verified_by_publisher',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='verified_papers', to=settings.AUTH_USER_MODEL),
        ),
    ]
