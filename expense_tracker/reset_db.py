import os
import shutil
import sys

def reset_database():
    # Change to the project directory
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    
    print("Step 1: Backing up database...")
    if os.path.exists('db.sqlite3'):
        shutil.copy2('db.sqlite3', 'db_backup.sqlite3')
        print("  - Created backup at db_backup.sqlite3")
    
    print("\nStep 2: Removing existing database...")
    if os.path.exists('db.sqlite3'):
        os.remove('db.sqlite3')
        print("  - Removed db.sqlite3")
    
    print("\nStep 3: Cleaning up migrations...")
    migrations_dir = os.path.join('expenses', 'migrations')
    if os.path.exists(migrations_dir):
        for filename in os.listdir(migrations_dir):
            if filename != '__init__.py' and filename.endswith('.py'):
                file_path = os.path.join(migrations_dir, filename)
                os.remove(file_path)
                print(f"  - Removed {file_path}")
    
    print("\nStep 4: Creating new migrations...")
    os.system('python manage.py makemigrations')
    
    print("\nStep 5: Applying migrations...")
    os.system('python manage.py migrate')
    
    print("\nReset complete!")
    print("\nNext steps:")
    print("1. Create a superuser: python manage.py createsuperuser")
    print("2. Start the development server: python manage.py runserver")

if __name__ == "__main__":
    print("This script will reset your database and migrations.")
    confirm = input("Are you sure you want to continue? (y/n): ")
    if confirm.lower() == 'y':
        reset_database()
    else:
        print("Operation cancelled.")
        sys.exit(0)
