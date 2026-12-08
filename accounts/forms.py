from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import PhoneVerificationForm


class SignUpForm(UserCreationForm):
    email = forms.EmailField(required=True) 

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'email')


class PhoneVerificationFormForm(forms.ModelForm):
    phone_number = forms.RegexField(
        regex=r'^\+[1-9][0-9]{1,14}$',
        max_length=16,
        help_text='Include the country code, for example +15551234567.',
        error_messages={'invalid': 'Enter a phone number in international format, starting with +.'},
    )

    class Meta:
        model = PhoneVerificationForm
        fields = ['phone_number']


class OTPForm(forms.Form):
    code = forms.RegexField(
        regex=r'^[0-9]{6}$',
        min_length=6,
        max_length=6,
        label='Verification code',
        error_messages={'invalid': 'Enter the six-digit verification code.'},
        widget=forms.TextInput(attrs={'autocomplete': 'one-time-code', 'inputmode': 'numeric'}),
    )
