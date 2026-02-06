import os
import sys
import django

# Set up Django environment
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'expense_tracker.settings')
django.setup()

# Now run the migrations
from django.core.management import execute_from_command_line

def run_migrations():
    print("Running migrations...")
    try:
        execute_from_command_line(['manage.py', 'makemigrations'])
        print("Migrations created successfully!")
    except Exception as e:
        print(f"Error creating migrations: {e}")

if __name__ == "__main__":
    run_migrations()
