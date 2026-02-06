"""
API Views for the expenses app.

This module contains all the API views for the expenses app,
which are used for AJAX requests and data fetching.
"""
from datetime import datetime
import csv
import io
import json

from django.db.models import Sum, F, Q, Count, Case, When, Value, IntegerField, DecimalField
from django.db.models.functions import TruncMonth, Coalesce
from django.http import JsonResponse, HttpResponse
from django.views import View
from rest_framework import status, generics, permissions, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.decorators import action

from expenses.models import Expense, Category, Budget, Profile
from expenses.serializers import (
    ExpenseSerializer, CategorySerializer, BudgetSerializer, UserProfileSerializer
)
from expenses.utils import export_to_excel, export_to_pdf


class ExpenseListCreateAPIView(generics.ListCreateAPIView):
    """API endpoint for listing and creating expenses."""
    serializer_class = ExpenseSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """Return expenses for the current user."""
        return Expense.objects.filter(user=self.request.user).order_by('-date')

    def perform_create(self, serializer):
        """Set the user to the current user when creating an expense."""
        serializer.save(user=self.request.user)


class ExpenseRetrieveUpdateDestroyAPIView(generics.RetrieveUpdateDestroyAPIView):
    """API endpoint for retrieving, updating, and deleting an expense."""
    serializer_class = ExpenseSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """Return expenses for the current user."""
        return Expense.objects.filter(user=self.request.user)


class CategoryListCreateAPIView(generics.ListCreateAPIView):
    """API endpoint for listing and creating categories."""
    serializer_class = CategorySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """Return categories for the current user."""
        return Category.objects.filter(Q(user=self.request.user) | Q(user__isnull=True))

    def perform_create(self, serializer):
        """Set the user to the current user when creating a category."""
        serializer.save(user=self.request.user)


class CategoryRetrieveUpdateDestroyAPIView(generics.RetrieveUpdateDestroyAPIView):
    """API endpoint for retrieving, updating, and deleting a category."""
    serializer_class = CategorySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """Return categories for the current user."""
        return Category.objects.filter(Q(user=self.request.user) | Q(user__isnull=True))


class BudgetListCreateAPIView(generics.ListCreateAPIView):
    """API endpoint for listing and creating budgets."""
    serializer_class = BudgetSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """Return budgets for the current user."""
        return Budget.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        """Set the user to the current user when creating a budget."""
        serializer.save(user=self.request.user)


class BudgetRetrieveUpdateDestroyAPIView(generics.RetrieveUpdateDestroyAPIView):
    """API endpoint for retrieving, updating, and deleting a budget."""
    serializer_class = BudgetSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """Return budgets for the current user."""
        return Budget.objects.filter(user=self.request.user)


class ExpenseSummaryAPIView(APIView):
    """API endpoint for expense summary data."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        """Return expense summary data for the current user."""
        # Get date range from query parameters
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        # Filter expenses by user and date range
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
        
        return Response(data)


class CategoryDataAPIView(APIView):
    """API endpoint for category-wise expense data."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        """Return category-wise expense data for the current user."""
        # Get date range from query parameters
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        # Filter expenses by user and date range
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
        
        return Response(list(category_data))


class BudgetSummaryAPIView(APIView):
    """API endpoint for budget summary data."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        """Return budget summary data for the current user."""
        # Get current month and year
        today = datetime.today()
        year = int(request.query_params.get('year', today.year))
        month = int(request.query_params.get('month', today.month))
        
        # Get all budgets for the user
        budgets = Budget.objects.filter(
            user=request.user,
            start_date__lte=datetime(year, month, 1),
            end_date__gte=datetime(year, month, 1)
        )
        
        # Calculate total budget and total spent
        total_budget = budgets.aggregate(total=Sum('amount'))['total'] or 0
        
        # Get all expenses for the month
        expenses = Expense.objects.filter(
            user=request.user,
            date__year=year,
            date__month=month
        )
        
        total_spent = expenses.aggregate(total=Sum('amount'))['total'] or 0
        
        # Calculate budget by category
        budget_data = []
        for budget in budgets:
            category_expenses = expenses.filter(category=budget.category)
            category_total = category_expenses.aggregate(total=Sum('amount'))['total'] or 0
            
            budget_data.append({
                'category': budget.category.name,
                'budget': float(budget.amount),
                'spent': float(category_total),
                'remaining': float(budget.amount - category_total),
                'percentage_used': min(100, round((category_total / budget.amount) * 100, 2)) if budget.amount > 0 else 0
            })
        
        # Prepare response data
        data = {
            'month': f"{year}-{month:02d}",
            'total_budget': float(total_budget),
            'total_spent': float(total_spent),
            'remaining_budget': float(total_budget - total_spent),
            'budgets': budget_data
        }
        
        return Response(data)


class ExportExpenseCSVAPIView(APIView):
    """API endpoint for exporting expenses to CSV."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        """Return expenses as a CSV file."""
        # Get date range from query parameters
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        # Filter expenses by user and date range
        expenses = Expense.objects.filter(user=request.user)
        
        if start_date:
            expenses = expenses.filter(date__gte=start_date)
        if end_date:
            expenses = expenses.filter(date__lte=end_date)
        
        # Create the HttpResponse object with CSV header
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="expenses.csv"'
        
        # Create the CSV writer
        writer = csv.writer(response)
        
        # Write the header row
        writer.writerow(['Date', 'Category', 'Amount', 'Description'])
        
        # Write data rows
        for expense in expenses:
            writer.writerow([
                expense.date.strftime('%Y-%m-%d'),
                expense.category.name if expense.category else 'Uncategorized',
                str(expense.amount),
                expense.description or ''
            ])
        
        return response


class ExportExpenseExcelAPIView(APIView):
    """API endpoint for exporting expenses to Excel."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        """Return expenses as an Excel file."""
        # Get date range from query parameters
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        # Filter expenses by user and date range
        expenses = Expense.objects.filter(user=request.user)
        
        if start_date:
            expenses = expenses.filter(date__gte=start_date)
        if end_date:
            expenses = expenses.filter(date__lte=end_date)
        
        # Prepare data for export
        data = [
            ['Date', 'Category', 'Amount', 'Description']
        ]
        
        for expense in expenses:
            data.append([
                expense.date.strftime('%Y-%m-%d'),
                expense.category.name if expense.category else 'Uncategorized',
                float(expense.amount),
                expense.description or ''
            ])
        
        # Generate Excel file
        excel_file = export_to_excel(data, 'Expenses')
        
        # Create the HttpResponse object with Excel header
        response = HttpResponse(
            excel_file.read(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = 'attachment; filename="expenses.xlsx"'
        
        return response


class ExportExpensePDFAPIView(APIView):
    """API endpoint for exporting expenses to PDF."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        """Return expenses as a PDF file."""
        # Get date range from query parameters
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        # Filter expenses by user and date range
        expenses = Expense.objects.filter(user=request.user)
        
        if start_date:
            expenses = expenses.filter(date__gte=start_date)
        if end_date:
            expenses = expenses.filter(date__lte=end_date)
        
        # Prepare data for export
        data = [
            ['Date', 'Category', 'Amount', 'Description']
        ]
        
        for expense in expenses:
            data.append([
                expense.date.strftime('%Y-%m-%d'),
                expense.category.name if expense.category else 'Uncategorized',
                f"${expense.amount:.2f}",
                expense.description or ''
            ])
        
        # Generate PDF
        pdf_file = export_to_pdf(
            'Expense Report',
            'Expense Report',
            data,
            ['20%', '20%', '15%', '45%']
        )
        
        # Create the HttpResponse object with PDF header
        response = HttpResponse(pdf_file, content_type='application/pdf')
        response['Content-Disposition'] = 'attachment; filename="expenses.pdf"'
        
        return response


class UserProfileAPIView(generics.RetrieveUpdateAPIView):
    """API endpoint for user profile."""
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        """Return the profile for the current user."""
        profile, created = Profile.objects.get_or_create(user=self.request.user)
        return profile
