
import os
import sys

# Add project to path (current directory)
sys.path.append(os.getcwd())

# Set DATABASE_URL to trigger the production logic in settings.py
os.environ['DATABASE_URL'] = 'postgres://user:pass@localhost:5432/db'
os.environ['DJANGO_SETTINGS_MODULE'] = 'gestiongaraje.settings'

try:
    import django
    django.setup()
    from django.conf import settings
    print(f"DATABASES: {settings.DATABASES}")
    print("Success: Settings loaded.")
except Exception as e:
    print(f"Caught expected error: {e}")
    # Print traceback to be sure
    import traceback
    traceback.print_exc()
