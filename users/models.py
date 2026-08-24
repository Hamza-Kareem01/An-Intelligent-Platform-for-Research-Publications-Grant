from django.contrib.auth.models import AbstractUser
from django.db import models


class CustomUser(AbstractUser):
    ROLE_CHOICES = [
        ('researcher', 'Researcher'),
        ('publisher', 'Publisher'),
        ('funding_agency', 'Funding Agency'),
        ('donor', 'Donor'),
    ]

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='researcher'
    )
    profile_picture = models.ImageField(upload_to='profile_pictures/', blank=True, null=True)

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"

    @property
    def is_researcher(self):
        return self.role == 'researcher'

    @property
    def is_publisher(self):
        return self.role == 'publisher'

    @property
    def is_funding_agency(self):
        return self.role == 'funding_agency'

    @property
    def is_donor(self):
        return self.role == 'donor'
