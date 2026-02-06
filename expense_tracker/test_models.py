import os
import sys
import django

# Set up Django environment
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'expense_tracker.settings')
django.setup()

# Now import the models
from expenses.models import Budget, BudgetAlert

print("Testing Budget model...")
try:
    budget = Budget(amount=1000, month=1, year=2023)
    print("Budget model test passed!")
except Exception as e:
    print(f"Error with Budget model: {e}")

print("\nTesting BudgetAlert model...")
try:
    alert = BudgetAlert(alert_type='percentage', threshold=80)
    print("BudgetAlert model test passed!")
except Exception as e:
    print(f"Error with BudgetAlert model: {e}")
