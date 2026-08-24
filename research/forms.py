from django import forms
from .models import ResearchPaper

class ResearchPaperForm(forms.ModelForm):
    class Meta:
        model = ResearchPaper
        fields = ['title', 'category', 'abstract', 'supervisor_email', 'duration_months', 'pdf', 'supervisor_signature', 'funding_required']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter research paper title'}),
            'abstract': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Enter abstract (max 500 words)'}),
            'supervisor_email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'supervisor@university.edu', 'required': True}),
            'duration_months': forms.NumberInput(attrs={'class': 'form-control', 'min': '1', 'max': '60'}),
            'funding_required': forms.NumberInput(attrs={'class': 'form-control', 'min': '100', 'step': '50', 'placeholder': '$'}),
            'pdf': forms.FileInput(attrs={'class': 'form-control'}),
            'supervisor_signature': forms.FileInput(attrs={'class': 'form-control'}),
        }


class RejectionForm(forms.Form):
    """Used by both publisher and funding agency to reject a research paper."""
    reason = forms.CharField(
        label='Rejection Reason',
        min_length=10,
        max_length=1000,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 4,
            'placeholder': 'Please provide a clear reason for rejection so the researcher can improve their submission...',
            'id': 'id_rejection_reason',
            'required': True,
        }),
        help_text='Minimum 10 characters. This will be sent to the researcher.'
    )
