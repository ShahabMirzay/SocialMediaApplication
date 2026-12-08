
from django.contrib.auth.models import User
from django.shortcuts import render

def profile_view(request):
    user = request.user

    return render(request, 'profile.html', {'user': user})