from django.conf import settings

def user_currency(request):
    currency = 'USD'  # default
    if hasattr(request, 'user') and request.user.is_authenticated:
        try:
            currency = request.user.profile.currency
        except Exception:
            pass
    return {'user_currency': currency}
