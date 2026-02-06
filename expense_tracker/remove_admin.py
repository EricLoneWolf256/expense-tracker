import os
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'expense_tracker.settings')
django.setup()

# Now we can import Django models
from django.contrib.auth import get_user_model

def remove_superuser(username):
    User = get_user_model()
    try:
        user = User.objects.get(username=username, is_superuser=True)
        print(f"Found superuser: {user.username} (ID: {user.id})")
        confirm = input(f"Are you sure you want to delete superuser '{user.username}'? (yes/no): ")
        if confirm.lower() == 'yes':
            user.delete()
            print(f"Successfully deleted superuser: {username}")
        else:
            print("Operation cancelled.")
    except User.DoesNotExist:
        print(f"No superuser found with username: {username}")
    except Exception as e:
        print(f"An error occurred: {str(e)}")

if __name__ == "__main__":
    remove_superuser('hp')
