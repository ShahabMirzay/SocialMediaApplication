import logging
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone
from requests.exceptions import RequestException
from twilio.base.exceptions import TwilioException
from twilio.rest import Client

from .forms import OTPForm, PhoneVerificationFormForm, SignUpForm
from .models import PhoneVerificationForm

logger = logging.getLogger(__name__)

def sign_up(request):
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('login')
    else:
        form = SignUpForm()

    return render(request, 'sign.html', {'form': form})

@login_required(login_url='login')
def send_verification_code(request):
    if request.method == 'POST':
        form = PhoneVerificationFormForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                verification, _ = PhoneVerificationForm.objects.select_for_update().get_or_create(
                    user=request.user,
                    defaults={'phone_number': form.cleaned_data['phone_number']},
                )
                if verification.otp_sent_at and timezone.now() < verification.otp_sent_at + timedelta(minutes=1):
                    form.add_error(None, 'Please wait one minute before requesting another code.')
                else:
                    verification.phone_number = form.cleaned_data['phone_number']
                    code = verification.generate_otp()
                    if settings.DEBUG:
                        logger.info(f'SMS mock mode: OTP code={code} for {verification.phone_number}')
                        return redirect('verify_otp')
                    try:
                        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
                        client.messages.create(
                            body=f"Your verification code is {code}",
                            from_=settings.TWILIO_PHONE_NUMBER,
                            to=verification.phone_number,
                        )
                    except (TwilioException, RequestException):
                        logger.exception('Failed to send phone verification code')
                        verification.otp_code = ''
                        verification.otp_expires_at = None
                        verification.save(update_fields=['otp_code', 'otp_expires_at'])
                        form.add_error(None, 'Could not send the code. Please try again later.')
                    else:
                        return redirect('verify_otp')
    else:
        form = PhoneVerificationFormForm()

    return render(request, 'phone_verification.html', {'form': form})


@login_required(login_url='login')
def verify_otp(request):
    form = OTPForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            verification = PhoneVerificationForm.objects.select_for_update().filter(user=request.user).first()
            if verification and verification.verify_otp(form.cleaned_data['code']):
                messages.success(request, 'Your phone number has been verified.')
                return redirect('profile')
        form.add_error('code', 'Invalid or expired code. Request a new code if needed.')
    return render(request, 'verify_otp.html', {'form': form})
