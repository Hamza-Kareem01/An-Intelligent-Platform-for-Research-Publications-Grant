# from django.contrib import admin
# from .models import ResearchPaper

# class ResearchPaperAdmin(admin.ModelAdmin):
#     list_display = ('title', 'researcher', 'funding_required', 'current_funding', 'is_verified')
#     list_filter = ('is_verified',)
#     search_fields = ('title',)

# admin.site.register(ResearchPaper, ResearchPaperAdmin)


from django.contrib import admin
from .models import ResearchPaper

# AI import (Groq LLM-based)
try:
    from .utils.ai_utils import generate_ai_summary, extract_keywords
except ImportError:
    generate_ai_summary = None
    extract_keywords = None


@admin.register(ResearchPaper)
class ResearchPaperAdmin(admin.ModelAdmin):
    list_display = ('title', 'researcher', 'category', 'funding_required', 'current_funding',
                    'is_verified', 'publisher_verified', 'publisher_rejected',
                    'agency_approved', 'agency_rejected', 'is_public', 'created_at')
    list_filter = ('is_verified', 'publisher_verified', 'publisher_rejected',
                   'agency_approved', 'agency_rejected', 'is_public', 'category')
    search_fields = ('title', 'researcher__username', 'abstract')
    readonly_fields = (
        'ai_summary', 'keywords', 'created_at',
        'publisher_verified', 'publisher_name', 'verified_by_publisher', 'acceptance_letter',
        'publisher_rejected', 'publisher_rejection_reason', 'rejected_by_publisher', 'publisher_rejected_at',
        'agency_approved', 'approved_by_agency', 'agency_review_notes', 'is_public',
        'agency_rejected', 'agency_rejection_reason', 'rejected_by_agency', 'agency_rejected_at',
    )
    actions = ['verify_papers', 'regenerate_ai']

    def verify_papers(self, request, queryset):
        updated = queryset.update(is_verified=True)
        self.message_user(request, f"{updated} paper(s) verified successfully.")
    verify_papers.short_description = "Mark selected papers as Verified"

    def regenerate_ai(self, request, queryset):
        """Regenerate AI summary and keywords for selected papers using Groq LLM."""
        success_count = 0
        for paper in queryset:
            if paper.abstract:
                try:
                    if generate_ai_summary:
                        paper.ai_summary = generate_ai_summary(paper.abstract)
                    if extract_keywords:
                        keywords_list = extract_keywords(paper.abstract + " " + paper.title)
                        paper.keywords = ", ".join(keywords_list)
                    paper.save(update_fields=['ai_summary', 'keywords'])
                    success_count += 1
                except Exception as e:
                    print(f"AI Regeneration Error for '{paper.title}': {e}")
        self.message_user(request, f"AI summary regenerated for {success_count} paper(s).")
    regenerate_ai.short_description = "🤖 Regenerate AI Summary & Keywords"

    def save_model(self, request, obj, form, change):
        # AI PROCESSING FOR ADMIN
        if obj.abstract and (not obj.ai_summary or not obj.keywords):
            try:
                if generate_ai_summary:
                    obj.ai_summary = generate_ai_summary(obj.abstract)
                if extract_keywords:
                    keywords_list = extract_keywords(obj.abstract + " " + obj.title)
                    obj.keywords = ", ".join(keywords_list)
            except Exception as e:
                print(f"AI Error: {e}")
                obj.ai_summary = obj.abstract[:200]
                obj.keywords = ""

        super().save_model(request, obj, form, change)