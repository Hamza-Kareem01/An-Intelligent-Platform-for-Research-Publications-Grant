from django.contrib import admin
from .models import Donation


@admin.register(Donation)
class DonationAdmin(admin.ModelAdmin):
    list_display = ['donor', 'research_paper', 'amount', 'created_at']
    list_filter = ['created_at', 'research_paper']
    search_fields = ['donor__username', 'research_paper__title']
    readonly_fields = ['created_at']
    ordering = ['-created_at']
