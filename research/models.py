from django.db import models
from django.conf import settings

# 🤖 AI import (Groq LLM-based)
try:
    from .utils.ai_utils import generate_ai_summary, extract_keywords
except ImportError:
    generate_ai_summary = None
    extract_keywords = None

try:
    from .utils.ai_classification import classify_research_domain
except ImportError:
    classify_research_domain = None

User = settings.AUTH_USER_MODEL


class ResearchPaper(models.Model):
    CATEGORY_CHOICES = (
        ('ai_ml', 'AI/ML'),
        ('biotech', 'Biotechnology'),
        ('engineering', 'Engineering'),
        ('social_sciences', 'Social Sciences'),
        ('other', 'Other'),
    )

    researcher = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(max_length=255)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='other')
    abstract = models.TextField()
    supervisor_email = models.EmailField(blank=False)
    duration_months = models.PositiveIntegerField(default=12)
    pdf = models.FileField(upload_to='papers/')
    supervisor_signature = models.FileField(upload_to='signatures/', blank=True)

    current_funding = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    funding_required = models.DecimalField(max_digits=10, decimal_places=2)
    total_donated = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    supporters_count = models.PositiveIntegerField(default=0)

    # AI fields
    ai_summary = models.TextField(blank=True, null=True)
    keywords = models.TextField(blank=True, null=True)
    research_domain = models.CharField(max_length=100, blank=True, null=True)

    # NLP Similarity / Fraud Detection
    similarity_score = models.FloatField(null=True, blank=True)
    is_suspicious = models.BooleanField(default=False)
    similar_paper = models.ForeignKey(
        'self', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='similar_submissions'
    )

    is_verified = models.BooleanField(default=False)

    # Publisher verification fields
    publisher_verified = models.BooleanField(default=False)
    publisher_name = models.CharField(max_length=255, blank=True, null=True)
    acceptance_letter = models.FileField(upload_to='acceptance_letters/', blank=True, null=True)
    verified_by_publisher = models.ForeignKey(
        'users.CustomUser',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='verified_papers'
    )

    # Publisher rejection fields (audit trail)
    publisher_rejected = models.BooleanField(default=False)
    publisher_rejection_reason = models.TextField(blank=True, null=True)
    rejected_by_publisher = models.ForeignKey(
        'users.CustomUser',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='publisher_rejected_papers'
    )
    publisher_rejected_at = models.DateTimeField(null=True, blank=True)

    # Funding Agency approval fields
    agency_approved = models.BooleanField(default=False)
    approved_by_agency = models.ForeignKey(
        'users.CustomUser',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approved_papers'
    )
    agency_review_notes = models.TextField(blank=True, null=True)
    is_public = models.BooleanField(default=False)  # Only public after agency approval

    # Funding Agency rejection fields (audit trail)
    agency_rejected = models.BooleanField(default=False)
    agency_rejection_reason = models.TextField(blank=True, null=True)
    rejected_by_agency = models.ForeignKey(
        'users.CustomUser',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='agency_rejected_papers'
    )
    agency_rejected_at = models.DateTimeField(null=True, blank=True)

    # Fund Release System
    is_fund_released = models.BooleanField(default=False)
    fund_released_at = models.DateTimeField(null=True, blank=True)
    fund_released_by = models.ForeignKey(
        'users.CustomUser',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='released_funds'
    )
    release_note = models.TextField(blank=True, null=True)

    @property
    def is_rejected(self):
        """Convenience property: True if rejected by publisher OR agency."""
        return self.publisher_rejected or self.agency_rejected

    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        # 🤖 AUTO AI PROCESSING (Groq Llama 3.3)
        if self.abstract and (not self.ai_summary or not self.keywords):
            try:
                if generate_ai_summary and not self.ai_summary:
                    self.ai_summary = generate_ai_summary(self.abstract)
                if extract_keywords and not self.keywords:
                    keywords_list = extract_keywords(self.abstract)
                    self.keywords = ", ".join(keywords_list) if keywords_list else ""
            except Exception as e:
                print(f"AI Error: {e}")
                if not self.ai_summary:
                    self.ai_summary = self.abstract[:200]
                if not self.keywords:
                    self.keywords = ""

        # Research Domain Classification
        if not self.research_domain:
            if classify_research_domain:
                self.research_domain = classify_research_domain(self.abstract or "")
            else:
                self.research_domain = "Other"

        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class Notification(models.Model):
    NOTIFICATION_TYPES = [
        ('paper_submission', 'Paper Submission'),
        ('verification', 'Verification Update'),
        ('approval', 'Agency Approval'),
        ('donation', 'New Donation'),
        ('general', 'General'),
    ]

    user = models.ForeignKey('users.CustomUser', on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=255)
    message = models.TextField()
    notification_type = models.CharField(max_length=50, choices=NOTIFICATION_TYPES, default='general')
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    link = models.URLField(blank=True, null=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} - {self.user}"


class Message(models.Model):
    sender = models.ForeignKey('users.CustomUser', on_delete=models.CASCADE, related_name='sent_messages')
    receiver = models.ForeignKey('users.CustomUser', on_delete=models.CASCADE, related_name='received_messages')
    research_paper = models.ForeignKey('research.ResearchPaper', on_delete=models.CASCADE, null=True, blank=True, related_name='messages')
    message = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['timestamp']
        
    def __str__(self):
        return f"Msg from {self.sender} to {self.receiver} - {self.timestamp.strftime('%Y-%m-%d %H:%M')}"
