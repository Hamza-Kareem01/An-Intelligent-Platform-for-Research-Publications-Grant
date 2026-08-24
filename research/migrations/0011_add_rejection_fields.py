import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('research', '0010_message'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='researchpaper',
            name='agency_rejected',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='researchpaper',
            name='agency_rejected_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='researchpaper',
            name='agency_rejection_reason',
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='researchpaper',
            name='publisher_rejected',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='researchpaper',
            name='publisher_rejected_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='researchpaper',
            name='publisher_rejection_reason',
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='researchpaper',
            name='rejected_by_agency',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='agency_rejected_papers', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='researchpaper',
            name='rejected_by_publisher',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='publisher_rejected_papers', to=settings.AUTH_USER_MODEL),
        ),
    ]
