# Standard library imports
import os
import json
import csv
import calendar
from datetime import date, datetime, timedelta
from decimal import Decimal
from io import StringIO

# Third-party imports
import pandas as pd
from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm, UserChangeForm
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db.models import Sum, Q, F, Count, Case, When, Value, IntegerField, DecimalField
from django.db.models.functions import Coalesce, TruncMonth
from django.middleware.csrf import get_token
from django.views.generic.edit import FormView
from django.http import (
    HttpResponse, HttpResponseRedirect, JsonResponse,
    HttpResponseForbidden, HttpResponseServerError, Http404
)
from django.shortcuts import render, redirect, get_object_or_404
from django.template.loader import render_to_string
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.translation import gettext_lazy as _
from django.views.decorators.csrf import csrf_protect, csrf_exempt, ensure_csrf_cookie
from django.views.decorators.http import require_POST
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic.edit import UpdateView
from django.views.generic import (
    CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView, View
)
from django.views.generic.edit import FormView
from .models import Expense, Category, Budget, Profile
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from .forms import (
    ExpenseForm, CategoryForm, BudgetForm,
    UserRegistrationForm, CurrencyUpdateForm, ProfileForm
)
# Constants
ITEMS_PER_PAGE = 10
DEFAULT_CURRENCY = 'USD'

# Get user model
User = get_user_model()

class CurrencyUpdateView(LoginRequiredMixin, UpdateView):
    model = Profile
    form_class = CurrencyUpdateForm
    template_name = 'expenses/currency_update.html'
    success_url = reverse_lazy('expenses:dashboard')

    def get_object(self, queryset=None):
        return self.request.user.profile

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, _('Currency preference updated successfully!'))
        return response

@login_required
def update_currency(request):
    if request.method == 'POST':
        try:
            profile = request.user.profile
        except Profile.DoesNotExist:
            # Create profile if it doesn't exist
            profile = Profile.objects.create(user=request.user, currency=DEFAULT_CURRENCY)
            
        form = CurrencyUpdateForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(
                request, 
                _('Currency preference updated successfully!'),
                extra_tags='currency success'
            )
            
            # If it's an AJAX request, return JSON response
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'status': 'success',
                    'message': str(_('Currency updated successfully')),
                    'currency': form.cleaned_data['currency']
                })
        else:
            messages.error(
                request,
                _('Failed to update currency. Please try again.'),
                extra_tags='currency error'
            )
            
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'status': 'error',
                    'message': str(_('Failed to update currency')),
                    'errors': form.errors
                })
        
        # Handle form validation errors
        messages.error(
            request,
            _('Please correct the errors below.'),
            extra_tags='currency error'
        )
    
    # Redirect to dashboard for non-AJAX requests
    return redirect('expenses:dashboard')

# Authentication Views
class RegisterView(FormView):
    """View for user registration."""
    template_name = 'expenses/register.html'
    form_class = UserRegistrationForm
    success_url = reverse_lazy('expenses:dashboard')

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(self.success_url)
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        """Add title to the context."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Register'
        return context

    def form_valid(self, form):
        """Process a valid form submission."""
        try:
            # Save the user (this will also create the profile)
            user = form.save()
            
            # Log the user in
            login(self.request, user)
            
            messages.success(
                self.request,
                'Registration successful! Welcome to Expense Tracker.'
            )
            return super().form_valid(form)
            
        except Exception as e:
            # Log the error for debugging
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Registration error: {str(e)}")
            
            # Add error message for the user
            messages.error(
                self.request,
                'An error occurred during registration. Please try again.'
            )
            return self.form_invalid(form)

# Dashboard View
@method_decorator(ensure_csrf_cookie, name='dispatch')
@method_decorator(login_required, name='dispatch')
class DashboardView(View):
    """Main dashboard view showing expense summary and charts."""
    template_name = 'expenses/dashboard.html'
    
    def get(self, request):
        today = timezone.now().date()
        last_month = today - timedelta(days=30)
        
        # Get or create user's profile and set currency
        from django.db import transaction
        with transaction.atomic():
            profile, created = Profile.objects.select_for_update().get_or_create(
                user=request.user,
                defaults={'currency': DEFAULT_CURRENCY}
            )
            currency = profile.currency or DEFAULT_CURRENCY
        
        # Get current month's budget
        current_budget = Budget.objects.filter(
            user=request.user,
            month=today.month,
            year=today.year
        ).first()
        
        # Get all expenses for the current month
        current_month_expenses = Expense.objects.select_related('category').filter(
            user=request.user,
            date__year=today.year,
            date__month=today.month
        )
        
        # Calculate totals - ensure we're using the correct currency
        total_spent = current_month_expenses.aggregate(
            total=Coalesce(Sum('amount'), Decimal('0.00'))
        )['total'] or Decimal('0.00')
        
        # Calculate remaining budget and budget percentage with proper error handling
        remaining_budget = Decimal('0.00')
        budget_percentage = 0
        abs_remaining_budget = Decimal('0.00')
        budget_amount = Decimal('0.00')
        
        if current_budget and hasattr(current_budget, 'amount') and current_budget.amount is not None:
            try:
                budget_amount = Decimal(str(current_budget.amount))
                spent_amount = Decimal(str(total_spent or '0.00'))
                remaining_budget = budget_amount - spent_amount
                abs_remaining_budget = abs(remaining_budget)
                if budget_amount > 0:
                    budget_percentage = float(min(100, (spent_amount / budget_amount) * 100))
            except (TypeError, ValueError, Decimal.InvalidOperation) as e:
                print(f"Error calculating budget: {e}")
                remaining_budget = Decimal('0.00')
                budget_percentage = 0
                budget_amount = Decimal('0.00')
        
        # Get currency symbol mapping
        CURRENCY_SYMBOLS = {
            # Major Global Currencies
            'USD': '$', 'EUR': '€', 'GBP': '£', 'JPY': '¥',
            'AUD': 'A$', 'CAD': 'C$', 'CHF': 'CHF', 'CNY': '¥',
            'INR': '₹', 'MXN': 'MXN$',
            
            # East African Community (EAC)
            'KES': 'KSh', 'TZS': 'TSh', 'UGX': 'USh', 
            'RWF': 'RF', 'BIF': 'FBu', 'SSP': '£',
            
            # West Africa
            'NGN': '₦', 'GHS': 'GH₵', 'XOF': 'CFA', 'XAF': 'FCFA',
            
            # Southern Africa
            'ZAR': 'R', 'BWP': 'P', 'NAD': 'N$', 'ZMW': 'K',
            'ZWL': 'Z$', 'MZN': 'MT', 'MUR': '₨',
            
            # North Africa
            'EGP': 'E£', 'MAD': 'MAD', 'DZD': 'د.ج', 
            'TND': 'د.ت', 'LYD': 'ل.د',
            
            # Other African Currencies
            'ETB': 'Br', 'SDG': 'ج.س', 'SOS': 'Sh.So.',
            'MGA': 'Ar', 'MRO': 'UM', 'GMD': 'D',
            'GNF': 'FG', 'LRD': 'L$', 'SLL': 'Le'
        }
        
        currency_symbol = CURRENCY_SYMBOLS.get(currency, '$')
        
        # Get recent expenses (last 5) with proper ordering and prefetching
        recent_expenses = Expense.objects.filter(
            user=request.user
        ).select_related('category').order_by('-date', '-id')[:5]
        
        # Get category spending for the current month
        category_spending = current_month_expenses.values(
            'category__name', 'category__color'
        ).annotate(
            total=Sum('amount')
        ).order_by('-total')
        
        # Get monthly spending for the last 6 months
        six_months_ago = today - timedelta(days=180)
        monthly_data = Expense.objects.filter(
            user=request.user,
            date__gte=six_months_ago
        ).annotate(
            month=TruncMonth('date')
        ).values('month').annotate(
            total=Sum('amount')
        ).order_by('month')
        
        # Prepare data for charts
        import json
        from django.core.serializers.json import DjangoJSONEncoder
        
        # Monthly expenses chart data
        monthly_expenses_data = {
            'labels': [item['month'].strftime('%b %Y') for item in monthly_data],
            'datasets': [{
                'label': 'Monthly Expenses',
                'data': [float(item['total']) for item in monthly_data],
                'backgroundColor': 'rgba(54, 162, 235, 0.2)',
                'borderColor': 'rgba(54, 162, 235, 1)',
                'borderWidth': 1,
                'tension': 0.3
            }]
        }
        
        # Category chart data
        category_data = {
            'labels': [item['category__name'] for item in category_spending],
            'datasets': [{
                'data': [float(item['total']) for item in category_spending],
                'backgroundColor': [item['category__color'] or '#3498db' for item in category_spending],
                'borderWidth': 1
            }]
        }
        
        # Convert to JSON for the template with error handling
        try:
            monthly_expenses_chart = json.dumps(monthly_expenses_data, cls=DjangoJSONEncoder)
        except (TypeError, ValueError):
            monthly_expenses_chart = '{}'
            
        try:
            category_chart = json.dumps(category_data, cls=DjangoJSONEncoder)
        except (TypeError, ValueError):
            category_chart = '{}'
        
        # Prepare the final context with proper type conversion
        context = {
            'today': today,
            'total_spent': float(total_spent),
            'total_expenses': float(total_spent),
            'current_budget': current_budget,
            'monthly_budget': current_budget,
            'budget_amount': float(budget_amount) if budget_amount is not None else 0.0,
            'remaining_budget': float(remaining_budget) if remaining_budget is not None else 0.0,
            'abs_remaining_budget': float(abs_remaining_budget) if abs_remaining_budget is not None else 0.0,
            'budget_percentage': float(budget_percentage) if budget_percentage is not None else 0.0,
            'budget_percentage_used': float(budget_percentage) if budget_percentage is not None else 0.0,
            'currency': currency,
            'currency_symbol': currency_symbol,
            'is_over_budget': remaining_budget is not None and remaining_budget < 0,
            'recent_expenses': recent_expenses,
            'category_spending': list(category_spending),
            'monthly_data': list(monthly_data),
            'monthly_spending': monthly_data,
            'monthly_expenses_chart': monthly_expenses_chart,
            'category_chart': category_chart,
            'remaining_days': (date(today.year, today.month, calendar.monthrange(today.year, today.month)[1]) - today).days
        }
        
        # Ensure CSRF token is set
        from django.middleware.csrf import get_token
        get_token(request)
        
        # Force refresh any cached data
        from django.core.cache import cache
        cache_key = f'dashboard_data_{request.user.id}'
        cache.delete(cache_key)
        
        # Add debug information
        if request.GET.get('debug') == '1':
            import pprint
            context['debug_info'] = {
                'current_budget': str(current_budget),
                'total_spent': total_spent,
                'remaining_budget': remaining_budget,
                'budget_percentage': budget_percentage,
                'recent_expenses_count': recent_expenses.count()
            }
        
        return render(request, self.template_name, context)

# Expense Views
class ExpenseListView(ListView):
    """View for listing all expenses with filtering and pagination."""
    model = Expense
    template_name = 'expenses/expense_list.html'
    context_object_name = 'expenses'
    paginate_by = ITEMS_PER_PAGE
    
    def get_queryset(self):
        queryset = Expense.objects.filter(user=self.request.user)\
            .select_related('category')\
            .order_by('-date', '-created_at')
            
        # Apply filters
        self.form = DateRangeForm(self.request.GET or None)
        if self.form.is_valid():
            start_date = self.form.cleaned_data.get('start_date')
            end_date = self.form.cleaned_data.get('end_date')
            
            if start_date:
                queryset = queryset.filter(date__gte=start_date)
            if end_date:
                queryset = queryset.filter(date__lte=end_date)
                
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['form'] = getattr(self, 'form', DateRangeForm())
        context['total_amount'] = self.get_queryset().aggregate(
            total=Coalesce(Sum('amount'), Decimal('0.00'))
        )['total']
        return context


class ExpenseCreateView(CreateView):
    """View for creating a new expense."""
    model = Expense
    form_class = ExpenseForm
    template_name = 'expenses/expense_form.html'
    success_url = reverse_lazy('expenses:dashboard')
    
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs
    
    def form_valid(self, form):
        print("Form is valid, starting form processing...")  # Debug
        form.instance.user = self.request.user
        print(f"User set to: {self.request.user}")  # Debug
        
        # Handle file upload
        if 'receipt' in self.request.FILES:
            print(f"Receipt file found: {self.request.FILES['receipt']}")  # Debug
            form.instance.receipt = self.request.FILES['receipt']
        
        # Start a transaction to ensure data consistency
        from django.db import transaction, connection
        with transaction.atomic():
            try:
                print("Attempting to save form...")  # Debug
                self.object = form.save(commit=False)
                
                # Ensure the user is set
                if not self.object.user_id:
                    self.object.user = self.request.user
                
                # Save the expense
                self.object.save()
                form.save_m2m()  # Save many-to-many data if any
                
                print(f"Form saved successfully! Object ID: {self.object.id}")  # Debug
                
                # Clear any cached dashboard data
                from django.core.cache import cache
                cache_key = f'dashboard_data_{self.request.user.id}'
                cache.delete(cache_key)
                print("Cache cleared")  # Debug
                
                # Prepare success message
                success_msg = str(_('Expense added successfully!'))
                
                # Prepare response data
                response_data = {
                    'success': True,
                    'message': success_msg,
                    'redirect_url': self.get_success_url()
                }
                
                # If this is an AJAX request, return a JSON response
                if self.request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    print("AJAX request detected, returning JSON response")  # Debug
                    from django.http import JsonResponse
                    return JsonResponse(response_data)
                
                # For non-AJAX requests, add message and redirect
                messages.success(self.request, success_msg)
                return super().form_valid(form)
                
            except Exception as e:
                print(f"Error saving form: {str(e)}")  # Debug
                print(f"Form data: {form.cleaned_data}")  # Debug
                print(f"Form errors: {form.errors}")  # Debug
                
                # Prepare error response
                error_msg = str(_('An error occurred while saving the expense. Please try again.'))
                
                if self.request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({
                        'success': False,
                        'message': error_msg,
                        'errors': form.errors.get_json_data()
                    }, status=400)
                
                messages.error(self.request, error_msg)
                return self.form_invalid(form)
                
    def form_invalid(self, form):
        print("Form is invalid")  # Debug
        print(f"Form errors: {form.errors}")  # Debug
        print(f"Form data: {form.data}")  # Debug
        
        # Handle AJAX requests
        if self.request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            from django.http import JsonResponse
            return JsonResponse({
                'success': False,
                'message': _('Please correct the errors below.'),
                'errors': form.errors.get_json_data()
            }, status=400)
            
        return super().form_invalid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = _('Add New Expense')
        return context


class ExpenseUpdateView(UpdateView):
    """View for updating an existing expense."""
    model = Expense
    form_class = ExpenseForm
    template_name = 'expenses/expense_form.html'
    success_url = reverse_lazy('expenses:dashboard')
    
    def get_queryset(self):
        return super().get_queryset().filter(user=self.request.user)
    
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs
    
    def form_valid(self, form):
        # Handle file upload
        if 'receipt' in self.request.FILES:
            form.instance.receipt = self.request.FILES['receipt']
        
        # Start a transaction to ensure data consistency
        from django.db import transaction
        with transaction.atomic():
            # Save the expense
            response = super().form_valid(form)
            
            # Clear any cached dashboard data
            from django.core.cache import cache
            cache_key = f'dashboard_data_{self.request.user.id}'
            cache.delete(cache_key)
            
            # Add success message
            messages.success(
                self.request, 
                _('Expense updated successfully!')
            )
            
            # If this is an AJAX request, return a JSON response
            if self.request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                from django.http import JsonResponse
                return JsonResponse({
                    'success': True,
                    'message': str(_('Expense updated successfully!')),
                    'redirect_url': self.get_success_url()
                })
            
            return response
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = _('Edit Expense')
        return context


class ExpenseDeleteView(DeleteView):
    """View for deleting an expense."""
    model = Expense
    template_name = 'expenses/expense_confirm_delete.html'
    success_url = reverse_lazy('expenses:dashboard')
    
    def get_queryset(self):
        return super().get_queryset().filter(user=self.request.user)
    
    def delete(self, request, *args, **kwargs):
        # Get the object before deletion to access user ID
        self.object = self.get_object()
        user_id = self.object.user_id
        
        # Delete the object
        response = super().delete(request, *args, **kwargs)
        
        # Clear any cached dashboard data
        from django.core.cache import cache
        cache_key = f'dashboard_data_{user_id}'
        cache.delete(cache_key)
        
        # Add success message
        messages.success(
            self.request, 
            _('Expense deleted successfully!')
        )
        
        # If this is an AJAX request, return a JSON response
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            from django.http import JsonResponse
            return JsonResponse({
                'success': True,
                'message': str(_('Expense deleted successfully!')),
                'redirect_url': self.get_success_url()
            })
            
        return response


@login_required
def expense_summary(request):
    """View for displaying expense summary and statistics."""
    today = timezone.now().date()
    
    # Get date range from request or default to current month
    form = DateRangeForm(request.GET or None)
    
    # Default to current month if form is not valid
    if not form.is_valid():
        first_day = today.replace(day=1)
        last_day = (first_day + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        form = DateRangeForm(initial={'start_date': first_day, 'end_date': last_day})
        start_date, end_date = first_day, last_day
    else:
        start_date = form.cleaned_data['start_date']
        end_date = form.cleaned_data['end_date']
    
    # Get expenses in the selected date range
    expenses = Expense.objects.filter(
        user=request.user,
        date__range=[start_date, end_date]
    ).select_related('category')
    
    # Calculate total expenses
    total_expenses = expenses.aggregate(total=Sum('amount'))['total'] or 0
    
    # Get category-wise summary
    category_summary = expenses.values('category__name', 'category__color')\
        .annotate(total=Sum('amount'))\
        .order_by('-total')
    
    # Calculate percentage for each category
    for category in category_summary:
        if total_expenses > 0:
            category['percentage'] = (category['total'] / total_expenses) * 100
        else:
            category['percentage'] = 0
    
    # Get monthly trend for the selected year
    year = today.year
    monthly_trend = []
    
    for month in range(1, 13):
        month_start = date(year, month, 1)
        month_end = (month_start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        
        monthly_total = Expense.objects.filter(
            user=request.user,
            date__range=[month_start, month_end]
        ).aggregate(total=Sum('amount'))['total'] or 0
        
        monthly_trend.append({
            'month': month_start.strftime('%b'),
            'total': float(monthly_total)
        })
    
    context = {
        'form': form,
        'start_date': start_date,
        'end_date': end_date,
        'total_expenses': total_expenses,
        'category_summary': category_summary,
        'monthly_trend': monthly_trend,
    }
    
    return render(request, 'expenses/expense_summary.html', context)

# Budget Views
class BudgetCreateView(LoginRequiredMixin, CreateView):
    """View for creating a new budget."""
    model = Budget
    form_class = BudgetForm
    template_name = 'expenses/budget_form.html'
    success_url = reverse_lazy('expenses:budget_list')
    
    def get_form_kwargs(self):
        """Pass the user to the form."""
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Add the form action URL to the context
        if self.request.GET.get('next'):
            context['next_url'] = self.request.GET.get('next')
        return context
    
    def post(self, request, *args, **kwargs):
        print("POST data:", request.POST)  # Debug: print raw POST data
        return super().post(request, *args, **kwargs)
    
    def form_valid(self, form):
        try:
            # Get the form data
            amount = form.cleaned_data.get('amount')
            month = form.cleaned_data.get('month')
            year = form.cleaned_data.get('year')
            currency = form.cleaned_data.get('currency', 'UGX').upper()
            
            # Create and save the budget using the form's save method
            budget = form.save(commit=False)
            budget.user = self.request.user
            budget.currency = currency
            
            # Save the budget
            budget.full_clean()  # Run model validation
            budget.save()
            
            # Clear any cached dashboard data
            from django.core.cache import cache
            cache_key = f'dashboard_data_{self.request.user.id}'
            cache.delete(cache_key)
            
            # Get the next URL if it exists
            next_url = self.request.POST.get('next') or self.request.GET.get('next')
            success_url = next_url if next_url else self.get_success_url()
            
            # Prepare success message
            success_msg = _('Budget saved successfully!')
            
            if self.request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': True,
                    'message': success_msg,
                    'redirect_url': str(success_url)
                })
            
            messages.success(self.request, success_msg)
            return redirect(success_url)
            
        except Exception as e:
            print(f"Error saving budget: {str(e)}")
            error_msg = _('An error occurred while saving the budget. Please try again.')
            
            if self.request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'message': error_msg,
                    'errors': {'__all__': [str(e)]}
                }, status=400)
            
            messages.error(self.request, error_msg)
            return self.form_invalid(form)
    
    def form_invalid(self, form):
        # Log form errors for debugging
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(
                    self.request,
                    f"{field}: {error}"
                )
                
        # Handle AJAX response
        if self.request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            from django.http import JsonResponse
            return JsonResponse({
                'success': False,
                'errors': form.errors.get_json_data(),
                'message': _('Please correct the errors below.')
            }, status=400)
            
        return super().form_invalid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = _('Create New Budget')
        return context


class BudgetListView(LoginRequiredMixin, ListView):
    """View for listing all budgets."""
    model = Budget
    template_name = 'expenses/budget_list.html'
    context_object_name = 'budgets'
    paginate_by = ITEMS_PER_PAGE
    
    def get_queryset(self):
        from django.db.models import Subquery, OuterRef, FloatField, ExpressionWrapper, F, Value, Case, When, DecimalField
        from django.db.models.functions import Cast, Coalesce
        
        # Get the user's expenses for each budget's month and year
        expenses_subquery = Expense.objects.filter(
            user=self.request.user,
            date__month=OuterRef('month'),
            date__year=OuterRef('year')
        ).values('user').annotate(
            total=Sum('amount', output_field=DecimalField(max_digits=12, decimal_places=2))
        ).values('total')
        
        return Budget.objects.filter(user=self.request.user).annotate(
            spent=Coalesce(
                Cast(Subquery(expenses_subquery), DecimalField(max_digits=12, decimal_places=2)),
                Value(0, output_field=DecimalField(max_digits=12, decimal_places=2))
            ),
            remaining_amount=ExpressionWrapper(
                F('amount') - F('spent'),
                output_field=DecimalField(max_digits=12, decimal_places=2)
            ),
            percentage=Case(
                When(
                    amount__gt=0,
                    then=ExpressionWrapper(
                        (F('spent') * 100) / F('amount'),
                        output_field=DecimalField(max_digits=12, decimal_places=2)
                    )
                ),
                default=Value(0, output_field=DecimalField(max_digits=12, decimal_places=2))
            )
        ).order_by('-year', '-month')


class BudgetUpdateView(LoginRequiredMixin, UpdateView):
    """View for updating an existing budget."""
    model = Budget
    form_class = BudgetForm
    template_name = 'expenses/budget_form.html'
    success_url = reverse_lazy('expenses:budget_list')
    
    def get_queryset(self):
        return Budget.objects.filter(user=self.request.user)
    
    def get_form_kwargs(self):
        """Pass the user to the form."""
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs
    
    def form_valid(self, form):
        month = form.cleaned_data['month']
        year = form.cleaned_data['year']
        currency = form.cleaned_data.get('currency', 'UGX').upper()
        
        # Check for existing budget for the same month and year (excluding current)
        if Budget.objects.filter(
            user=self.request.user,
            month=month,
            year=year
        ).exclude(pk=self.object.pk).exists():
            form.add_error(None, _('A budget already exists for this month and year.'))
            return self.form_invalid(form)
        
        # Start a transaction to ensure data consistency
        from django.db import transaction
        with transaction.atomic():
            # Save the budget
            self.object = form.save(commit=False)
            self.object.currency = currency
            self.object.save()
            
            # Update user's profile with the selected currency
            profile, created = Profile.objects.select_for_update().get_or_create(
                user=self.request.user,
                defaults={'currency': currency}
            )
            
            if not created and profile.currency != currency:
                profile.currency = currency
                profile.save(update_fields=['currency'])
            
            # Clear any cached dashboard data
            from django.core.cache import cache
            cache_key = f'dashboard_data_{self.request.user.id}'
            cache.delete(cache_key)
            
            # Add success message
            messages.success(
                self.request, 
                _('Budget updated successfully!')
            )
            
            # If this is an AJAX request, return a JSON response
            if self.request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                from django.http import JsonResponse
                return JsonResponse({
                    'success': True,
                    'message': str(_('Budget updated successfully!')),
                    'redirect_url': self.get_success_url()
                })
            
            return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = _('Update Budget')
        return context


class BudgetDeleteView(LoginRequiredMixin, DeleteView):
    """View for deleting a budget."""
    model = Budget
    template_name = 'expenses/budget_confirm_delete.html'
    success_url = reverse_lazy('expenses:dashboard')
    
    def get_queryset(self):
        return Budget.objects.filter(user=self.request.user)
    
    def delete(self, request, *args, **kwargs):
        # Get the object before deletion to access user ID
        self.object = self.get_object()
        user_id = self.object.user_id
        
        # Delete the object
        response = super().delete(request, *args, **kwargs)
        
        # Clear any cached dashboard data
        from django.core.cache import cache
        cache_key = f'dashboard_data_{user_id}'
        cache.delete(cache_key)
        
        # Add success message
        messages.success(
            self.request, 
            _('Budget deleted successfully!')
        )
        
        # If this is an AJAX request, return a JSON response
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            from django.http import JsonResponse
            return JsonResponse({
                'success': True,
                'message': str(_('Budget deleted successfully!')),
                'redirect_url': self.get_success_url()
            })
            
        return response


@login_required
def budget_summary(request, year=None, month=None):
    """View for displaying budget summary and analysis."""
    today = timezone.now().date()
    
    # If year and month are not provided, use current month
    if year is None or month is None:
        year = today.year
        month = today.month
    
    # Get the budget for the selected month
    try:
        budget = Budget.objects.get(
            user=request.user,
            year=year,
            month=month
        )
    except Budget.DoesNotExist:
        budget = None
        messages.warning(
            request, 
            _('No budget found for the selected month. Please create a budget first.')
        )
        return redirect('budget_create')
    
    # Get all categories
    categories = Category.objects.filter(user=request.user, is_active=True)
    
    # Get expenses for the selected month
    start_date = date(year, month, 1)
    _, last_day = calendar.monthrange(year, month)
    end_date = date(year, month, last_day)
    
    expenses = Expense.objects.filter(
        user=request.user,
        date__range=[start_date, end_date]
    ).select_related('category')
    
    # Calculate total spent
    total_spent = expenses.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    
    # Calculate category-wise spending
    category_spending = expenses.values('category__id', 'category__name', 'category__color')\
        .annotate(total=Sum('amount'))\
        .order_by('-total')
    
    # Add budget information to each category
    for category in categories:
        category_spent = sum(
            item['total'] 
            for item in category_spending 
            if item['category__id'] == category.id
        )
        
        # Calculate percentage of budget used
        if category.monthly_budget > 0:
            percentage_used = (category_spent / category.monthly_budget) * 100
        else:
            percentage_used = 0
        
        # Add to category object
        category.spent = category_spent
        category.remaining = max(0, category.monthly_budget - category_spent)
        category.percentage_used = min(100, percentage_used)
    
    # Calculate overall budget metrics
    remaining_budget = max(0, budget.amount - total_spent)
    if budget.amount > 0:
        budget_percentage_used = min(100, (total_spent / budget.amount) * 100)
    else:
        budget_percentage_used = 0
    
    # Get daily spending trend
    daily_spending = []
    for day in range(1, last_day + 1):
        day_date = date(year, month, day)
        day_total = expenses.filter(date=day_date).aggregate(total=Sum('amount'))['total'] or 0
        daily_spending.append({
            'date': day_date,
            'total': float(day_total)
        })
    
    context = {
        'budget': budget,
        'total_spent': total_spent,
        'remaining_budget': remaining_budget,
        'budget_percentage_used': budget_percentage_used,
        'categories': categories,
        'daily_spending': daily_spending,
        'current_date': today,
        'selected_date': date(year, month, 1),
        'next_month': (date(year, month, 1) + timedelta(days=32)).replace(day=1),
        'prev_month': (date(year, month, 1) - timedelta(days=1)).replace(day=1),
    }
    
    return render(request, 'expenses/budget_summary.html', context)

# Category Views
class CategoryListView(ListView):
    """View for listing all categories."""
    model = Category
    template_name = 'expenses/category_list.html'
    context_object_name = 'categories'
    
    def get_queryset(self):
        return Category.objects.filter(user=self.request.user)\
            .annotate(expense_count=Count('expenses'))\
            .order_by('name')


class CategoryCreateView(CreateView):
    """View for creating a new category."""
    model = Category
    form_class = CategoryForm
    template_name = 'expenses/category_form.html'
    success_url = reverse_lazy('expenses:category_list')
    
    def form_valid(self, form):
        form.instance.user = self.request.user
        response = super().form_valid(form)
        
        # Add success message with link to add expense
        from django.utils.html import format_html
        add_expense_url = reverse_lazy('expenses:expense_create')
        message = format_html(
            '{} <a href="{}" class="alert-link">Add an expense</a> with this category.',
            _('Category created successfully!'),
            add_expense_url
        )
        messages.success(self.request, message, extra_tags='safe')
        
        return response
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = _('Create New Category')
        return context


class CategoryUpdateView(UpdateView):
    """View for updating an existing category."""
    model = Category
    form_class = CategoryForm
    template_name = 'expenses/category_form.html'
    success_url = reverse_lazy('expenses:category_list')
    
    def get_queryset(self):
        return super().get_queryset().filter(user=self.request.user)
    
    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(
            self.request, 
            _('Category updated successfully!')
        )
        return response
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = _('Edit Category')
        return context


class CategoryDeleteView(DeleteView):
    """View for deleting a category."""
    model = Category
    template_name = 'expenses/category_confirm_delete.html'
    success_url = reverse_lazy('expenses:category_list')
    
    def get_queryset(self):
        return super().get_queryset().filter(user=self.request.user)
    
    def delete(self, request, *args, **kwargs):
        category = self.get_object()
        
        # Check if category is being used by any expenses
        if category.expense_set.exists():
            messages.error(
                request, 
                _('Cannot delete category "%s" because it is being used by one or more expenses.') % category.name
            )
            return redirect('category_list')
        
        response = super().delete(request, *args, **kwargs)
        messages.success(
            self.request, 
            _('Category deleted successfully!')
        )
        return response


# Profile and Settings Views
@login_required
def profile_view(request):
    """View for displaying and updating user profile."""
    user = request.user
    
    try:
        profile = user.profile
    except Profile.DoesNotExist:
        profile = Profile.objects.create(user=user, currency=DEFAULT_CURRENCY)
    
    if request.method == 'POST':
        # Handle profile picture upload
        if 'profile_picture' in request.FILES:
            profile.profile_picture = request.FILES['profile_picture']
            profile.save()
            messages.success(request, 'Profile picture updated successfully!')
            return redirect('profile')
            
        # Handle regular form submission
        user_form = UserRegistrationForm(
            request.POST, 
            instance=user,
            # Exclude password fields for profile updates
            exclude_fields=['password1', 'password2']
        )
        profile_form = ProfileForm(
            request.POST, 
            request.FILES, 
            instance=profile
        )
        
        if user_form.is_valid() and profile_form.is_valid():
            user = user_form.save(commit=False)
            # Don't change the password here
            if 'password1' in user_form.cleaned_data and user_form.cleaned_data['password1']:
                user.set_password(user_form.cleaned_data['password1'])
            user.save()
            profile_form.save()
            messages.success(
                request, 
                _('Your profile has been updated successfully!')
            )
            return redirect('profile')
    else:
        # Create a custom form instance that excludes password fields
        user_form = UserRegistrationForm(
            instance=user,
            exclude_fields=['password1', 'password2']
        )
        profile_form = ProfileForm(instance=profile)
    
    context = {
        'user_form': user_form,
        'profile_form': profile_form,
    }
    
    return render(request, 'expenses/profile.html', context)


@login_required
def change_password(request):
    """View for changing user password."""
    if request.method == 'POST':
        form = CustomPasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)  # Important to keep the user logged in
            messages.success(
                request, 
                _('Your password was successfully updated!')
            )
            return redirect('profile')
    else:
        form = CustomPasswordChangeForm(request.user)
    
    return render(request, 'expenses/change_password.html', {
        'form': form
    })


@login_required
def export_data(request):
    """View for exporting user data in various formats."""
    if request.method == 'POST':
        form = ExportDataForm(request.POST)
        
        if form.is_valid():
            export_format = form.cleaned_data['format']
            include_categories = form.cleaned_data['include_categories']
            include_receipts = form.cleaned_data['include_receipts']
            
            # Get user's expenses
            expenses = Expense.objects.filter(user=request.user)\
                .select_related('category')\
                .order_by('-date')
            
            # Get categories if needed
            categories = []
            if include_categories:
                categories = Category.objects.filter(user=request.user)
            
            # Prepare data based on format
            if export_format == 'csv':
                return export_to_csv(expenses, categories, include_receipts)
            elif export_format == 'pdf':
                return export_to_pdf(expenses, categories, include_receipts, request)
            elif export_format == 'json':
                return export_to_json(expenses, categories, include_receipts)
    else:
        form = ExportDataForm()
    
    return render(request, 'expenses/export_data.html', {
        'form': form
    })


def export_to_csv(expenses, categories, include_receipts):
    """Export data to CSV format."""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="expense_tracker_export.csv"'
    
    writer = csv.writer(response)
    
    # Write expenses
    writer.writerow(['Expenses'])
    writer.writerow(['Date', 'Category', 'Amount', 'Description', 'Payment Method'])
    
    for expense in expenses:
        writer.writerow([
            expense.date.strftime('%Y-%m-%d'),
            expense.category.name if expense.category else '',
            str(expense.amount),
            expense.description or '',
            expense.get_payment_method_display()
        ])
    
    # Write categories if needed
    if categories:
        writer.writerow([])
        writer.writerow(['Categories'])
        writer.writerow(['Name', 'Description', 'Monthly Budget'])
        
        for category in categories:
            writer.writerow([
                category.name,
                category.description or '',
                str(category.monthly_budget) if category.monthly_budget else ''
            ])
    
    return response


def export_to_pdf(expenses, categories, include_receipts, request):
    """Export data to PDF format."""
    from django.template.loader import get_template
    from xhtml2pdf import pisa
    
    template = get_template('expenses/export_pdf.html')
    
    context = {
        'expenses': expenses,
        'categories': categories,
        'include_receipts': include_receipts,
        'user': request.user,
        'export_date': timezone.now().strftime('%Y-%m-%d %H:%M:%S')
    }
    
    html = template.render(context)
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="expense_tracker_export.pdf"'
    
    # Create PDF
    pisa_status = pisa.CreatePDF(
        html, dest=response,
        encoding='utf-8'
    )
    
    if pisa_status.err:
        return HttpResponse('Error generating PDF', status=500)
    
    return response


def export_to_json(expenses, categories, include_receipts):
    """Export data to JSON format."""
    from django.core.serializers import serialize
    
    data = {
        'export_date': timezone.now().isoformat(),
        'expenses': [
            {
                'date': expense.date.isoformat(),
                'category': expense.category.name if expense.category else None,
                'amount': str(expense.amount),
                'description': expense.description,
                'payment_method': expense.get_payment_method_display(),
                'created_at': expense.created_at.isoformat(),
                'updated_at': expense.updated_at.isoformat()
            }
            for expense in expenses
        ]
    }
    
    if categories:
        data['categories'] = [
            {
                'name': category.name,
                'description': category.description,
                'monthly_budget': str(category.monthly_budget) if category.monthly_budget else None,
                'color': category.color,
                'icon': category.icon,
                'is_active': category.is_active
            }
            for category in categories
        ]
    
    response = HttpResponse(
        json.dumps(data, indent=2, ensure_ascii=False),
        content_type='application/json'
    )
    response['Content-Disposition'] = 'attachment; filename="expense_tracker_export.json"'
    
    return response


# API Views
@login_required
def api_expense_summary(request):
    """
    API endpoint for expense summary data.
    Returns JSON data for charts and statistics.
    """
    # Get date range from request
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    
    # Filter expenses by date range if provided
    expenses = Expense.objects.filter(user=request.user)
    
    if start_date:
        expenses = expenses.filter(date__gte=start_date)
    if end_date:
        expenses = expenses.filter(date__lte=end_date)
    
    # Calculate total expenses
    total_expenses = expenses.aggregate(total=Sum('amount'))['total'] or 0
    
    # Calculate expenses by category
    expenses_by_category = expenses.values('category__name').annotate(
        total=Sum('amount')
    ).order_by('-total')
    
    # Calculate monthly expenses
    monthly_expenses = expenses.annotate(
        month=TruncMonth('date')
    ).values('month').annotate(
        total=Sum('amount')
    ).order_by('month')
    
    # Prepare response data
    data = {
        'total_expenses': float(total_expenses),
        'expenses_by_category': list(expenses_by_category),
        'monthly_expenses': [
            {'month': item['month'].strftime('%Y-%m'), 'total': float(item['total'])}
            for item in monthly_expenses
        ]
    }
    
    return JsonResponse(data)


@login_required
def api_category_data(request):
    """
    API endpoint for category-wise expense data.
    Returns JSON data for pie/bar charts.
    """
    # Get date range from request
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    
    # Filter expenses by date range if provided
    expenses = Expense.objects.filter(user=request.user)
    
    if start_date:
        expenses = expenses.filter(date__gte=start_date)
    if end_date:
        expenses = expenses.filter(date__lte=end_date)
    
    # Calculate expenses by category with percentage
    category_data = expenses.values('category__name', 'category__color').annotate(
        total=Sum('amount')
    ).order_by('-total')
    
    # Calculate total for percentage calculation
    total = sum(item['total'] for item in category_data)
    
    # Add percentage to each category
    for item in category_data:
        item['percentage'] = round((item['total'] / total) * 100, 2) if total > 0 else 0
        item['total'] = float(item['total'])
    
    return JsonResponse(list(category_data), safe=False)


# Error Handlers
def handler404(request, exception):
    """Custom 404 error handler."""
    return render(request, 'errors/404.html', status=404)


def handler500(request):
    """Custom 500 error handler."""
    return render(request, 'errors/500.html', status=500)


def handler403(request, exception):
    """Custom 403 error handler."""
    return render(request, 'errors/403.html', status=403)


def handler400(request, exception):
    """Custom 400 error handler."""
    return render(request, 'errors/400.html', status=400)

