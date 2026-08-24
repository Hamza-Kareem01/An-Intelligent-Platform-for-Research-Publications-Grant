from django.db import models


class Donation(models.Model):
    donor = models.ForeignKey(
        'users.CustomUser',
        on_delete=models.CASCADE,
        related_name='donations'
    )
    research_paper = models.ForeignKey(
        'research.ResearchPaper',
        on_delete=models.CASCADE,
        related_name='donations'
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    message = models.TextField(blank=True, null=True, max_length=500)
    
    # Simulated Payment Fields for FYP Demo
    payment_method = models.CharField(
        max_length=50, 
        choices=[
            ('card', 'Credit/Debit Card'),
            ('jazzcash', 'JazzCash'),
            ('easypaisa', 'EasyPaisa'),
            ('bank_transfer', 'Bank Transfer')
        ],
        default='card'
    )
    transaction_id = models.CharField(max_length=100, blank=True, null=True, unique=True)
    payment_status = models.CharField(
        max_length=20,
        choices=[
            ('pending', 'Pending'),
            ('completed', 'Completed'),
            ('failed', 'Failed')
        ],
        default='completed'
    )
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.donor} donated {self.amount} to {self.research_paper.title}"
