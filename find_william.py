import os
import django
import sys

sys.stdout.reconfigure(encoding='utf-8')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestiongaraje.settings')
django.setup()

from garaje.models import Usuario_ClaveUnica

print("--- Searching for William ---")
users = Usuario_ClaveUnica.objects.filter(nombre__icontains='william')
for u in users:
    print(f"Found: {u.nombre} (ID: {u.id}, Role: {u.rol})")

print("\n--- All Users ---")
for u in Usuario_ClaveUnica.objects.all():
    print(f"User: {u.nombre} (ID: {u.id})")
