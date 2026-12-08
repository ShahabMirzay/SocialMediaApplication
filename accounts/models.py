import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.utils import timezone


class PhoneVerificationForm(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    phone_number = models.CharField(max_length=16)
    otp_code = models.CharField(max_length=128, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    otp_expires_at = models.DateTimeField(blank=True, null=True)
    otp_sent_at = models.DateTimeField(blank=True, null=True)
    failed_attempts = models.PositiveSmallIntegerField(default=0)
    is_verified = models.BooleanField(default=False)

    def generate_otp(self):
        code = f"{secrets.randbelow(1000000):06d}"
        self.otp_code = make_password(code)
        self.otp_sent_at = timezone.now()
        self.otp_expires_at = self.otp_sent_at + timedelta(minutes=10)
        self.failed_attempts = 0
        self.is_verified = False
        self.save()
        return code

    def if_otp_valid(self, code):
        if not self.otp_code or not self.otp_expires_at:
            return False
        return timezone.now() < self.otp_expires_at and check_password(code, self.otp_code)

    def verify_otp(self, code):
        if self.if_otp_valid(code):
            self.is_verified = True
            self.otp_code = ''
            self.otp_expires_at = None
            self.save()
            return True
        if self.otp_code and self.otp_expires_at and timezone.now() < self.otp_expires_at:
            self.failed_attempts += 1
            if self.failed_attempts >= 5:
                self.otp_code = ''
                self.otp_expires_at = None
            self.save()
        return False

    def __str__(self):
        return f"{self.user.username} - {self.phone_number} (verified: {self.is_verified})"