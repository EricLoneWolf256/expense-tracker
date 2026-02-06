import logging
from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.contrib.auth.views import LoginView as BaseLoginView
from django.shortcuts import redirect
from django.urls import reverse_lazy

logger = logging.getLogger(__name__)

class CustomLoginView(BaseLoginView):
    template_name = 'expenses/login.html'
    redirect_authenticated_user = True
    
    def get_success_url(self):
        next_url = self.request.GET.get('next')
        if next_url == '/dashboard/':
            return '/expenses/dashboard/'
        return next_url or '/expenses/dashboard/'
        
    def post(self, request, *args, **kwargs):
        """
        Handle POST requests: instantiate a form instance with the passed
        POST variables and then check if it's valid.
        """
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = None
        
        # Try to authenticate the user
        if username and password:
            user = authenticate(
                request=request,
                username=username,
                password=password
            )
            
            # If authentication fails, try with email
            if user is None and '@' in username:
                from django.contrib.auth import get_user_model
                User = get_user_model()
                try:
                    user_obj = User.objects.get(email__iexact=username)
                    user = authenticate(
                        request=request,
                        username=user_obj.username,
                        password=password
                    )
                except User.DoesNotExist:
                    pass
        
        if user is not None:
            login(request, user)
            return redirect(self.get_success_url())
        else:
            messages.error(request, 'Please enter a correct username/email and password. Note that both fields may be case-sensitive.')
            return self.form_invalid(self.get_form())
