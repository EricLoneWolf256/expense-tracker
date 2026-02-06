from django.urls import path
from django.views.generic import TemplateView
from django.contrib.auth.decorators import login_required

from . import views
from .views_debug import DebugBudgetView

app_name = 'expenses'

urlpatterns = [
    # Dashboard and Reports
    path('dashboard/', views.DashboardView.as_view(), name='dashboard'),
    path('reports/', views.expense_summary, name='expense_summary'),
    
    # Expenses
    path('expenses/', views.ExpenseListView.as_view(), name='expense_list'),
    path('expenses/add/', views.ExpenseCreateView.as_view(), name='expense_create'),
    path('expenses/<int:pk>/', views.ExpenseUpdateView.as_view(), name='expense_update'),
    path('expenses/<int:pk>/delete/', views.ExpenseDeleteView.as_view(), name='expense_delete'),
    
    # Categories
    path('categories/', views.CategoryListView.as_view(), name='category_list'),
    path('categories/add/', views.CategoryCreateView.as_view(), name='category_create'),
    path('categories/<int:pk>/', views.CategoryUpdateView.as_view(), name='category_update'),
    path('categories/<int:pk>/delete/', views.CategoryDeleteView.as_view(), name='category_delete'),
    
    # Currency
    path('currency/update/', login_required(views.CurrencyUpdateView.as_view()), name='update_currency'),
    
    # Budgets
    path('budgets/', views.BudgetListView.as_view(), name='budget_list'),
    path('budgets/add/', views.BudgetCreateView.as_view(), name='budget_create'),
    path('budgets/<int:pk>/', views.BudgetUpdateView.as_view(), name='budget_update'),
    path('budgets/<int:pk>/delete/', views.BudgetDeleteView.as_view(), name='budget_delete'),
    path('budgets/summary/', views.budget_summary, name='budget_summary'),
    path('budgets/summary/<int:year>/<int:month>/', views.budget_summary, name='budget_summary_month'),
    
    # Export
    path('export/', views.export_data, name='export_data'),
    
    # API (for AJAX/JavaScript)
    path('api/summary/', views.api_expense_summary, name='api_summary'),
    path('api/category-data/', views.api_category_data, name='api_category_data'),
    
    # Debug
    path('debug/budget/', DebugBudgetView.as_view(), name='debug_budget'),
    
    # Help and Documentation
    path('help/', TemplateView.as_view(template_name='expenses/help.html'), name='help'),
    path('about/', TemplateView.as_view(template_name='expenses/about.html'), name='about'),
]
