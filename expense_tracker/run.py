"""
Custom script to run the Django development server with Python 3.13 compatibility.
"""
import os
import sys

# Add the current directory to the path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

# Import the cgi shim before Django
import cgi_shim  # noqa

# Now import and run the development server
if __name__ == "__main__":
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'expense_tracker.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)
