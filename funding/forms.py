from django import forms
from .models import Donation


class DonationForm(forms.ModelForm):
    class Meta:
        model = Donation
        fields = ['amount', 'payment_method', 'message']
        widgets = {
            'amount': forms.NumberInput(attrs={
                'class': 'form-control form-control-lg text-center',
                'min': '1',
                'step': '0.01',
                'placeholder': 'Enter amount ($)',
                'id': 'donationAmount',
            }),
            'payment_method': forms.Select(attrs={
                'class': 'form-select form-select-lg',
                'id': 'paymentMethod',
            }),
            'message': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Leave a message of support (optional)',
                'id': 'donationMessage',
            }),
        }
        labels = {
            'amount': 'Donation Amount ($)',
            'payment_method': 'Payment Method',
            'message': 'Message (Optional)',
        }
