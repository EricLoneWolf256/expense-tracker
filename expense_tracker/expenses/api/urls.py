"""
API URL Configuration for the expenses app.

This module defines the URL patterns for the API endpoints used by the expenses app.
These endpoints are primarily used for AJAX requests and data fetching.
"""
from django.urls import path
from . import views

app_name = 'expenses_api'

urlpatterns = [
    # Expense API endpoints
    path('expenses/', views.ExpenseListCreateAPIView.as_view(), name='expense-list-create'),
    path('expenses/<int:pk>/', views.ExpenseRetrieveUpdateDestroyAPIView.as_view(), name='expense-detail'),
    
    # Category API endpoints
    path('categories/', views.CategoryListCreateAPIView.as_view(), name='category-list-create'),
    path('categories/<int:pk>/', views.CategoryRetrieveUpdateDestroyAPIView.as_view(), name='category-detail'),
    
    # Budget API endpoints
    path('budgets/', views.BudgetListCreateAPIView.as_view(), name='budget-list-create'),
    path('budgets/<int:pk>/', views.BudgetRetrieveUpdateDestroyAPIView.as_view(), name='budget-detail'),
    
    # Dashboard and reporting API endpoints
    path('summary/', views.ExpenseSummaryAPIView.as_view(), name='expense-summary'),
    path('category-data/', views.CategoryDataAPIView.as_view(), name='category-data'),
    path('budget-summary/', views.BudgetSummaryAPIView.as_view(), name='budget-summary'),
    
    # Export API endpoints
    path('export/expenses/csv/', views.ExportExpenseCSVAPIView.as_view(), name='export-expenses-csv'),
    path('export/expenses/excel/', views.ExportExpenseExcelAPIView.as_view(), name='export-expenses-excel'),
    path('export/expenses/pdf/', views.ExportExpensePDFAPIView.as_view(), name='export-expenses-pdf'),
    
    # User profile API endpoints
    path('profile/', views.UserProfileAPIView.as_view(), name='user-profile'),
]
