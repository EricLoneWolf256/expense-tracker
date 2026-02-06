from django.views import View
from django.shortcuts import render
from django.http import JsonResponse

class DebugBudgetView(View):
    def get(self, request):
        from expenses.forms import BudgetForm
        form = BudgetForm(user=request.user)
        return render(request, 'expenses/debug_budget_form.html', {'form': form})
    
    def post(self, request):
        from expenses.forms import BudgetForm
        form = BudgetForm(request.POST, user=request.user)
        return JsonResponse({
            'is_valid': form.is_valid(),
            'errors': dict(form.errors.items()),
            'cleaned_data': form.cleaned_data if hasattr(form, 'cleaned_data') else {},
            'post_data': dict(request.POST.items())
        })
