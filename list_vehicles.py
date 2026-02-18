import os
import django
import sys

sys.stdout.reconfigure(encoding='utf-8')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestiongaraje.settings')
django.setup()

from garaje.models import Vehiculo

print("--- Listing All Vehicles ---")
for v in Vehiculo.objects.all():
    print(f"Patente: {v.patente}, Dept: '{v.departamento}', State: '{v.estado}'")
