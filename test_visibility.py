import os
import django
import sys

sys.stdout.reconfigure(encoding='utf-8')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestiongaraje.settings')
django.setup()

from garaje.models import Usuario_ClaveUnica, Vehiculo
from django.db.models import Q

print("--- Testing Vehicle Visibility ---")
user = Usuario_ClaveUnica.objects.get(nombre='seba')
print(f"User: {user.nombre}, Rol: {user.rol}, Area: '{user.area}'")

# Simulate Form Logic
queryset = Vehiculo.objects.filter(estado='DISPONIBLE')
print(f"Total Available Vehicles: {queryset.count()}")

if user.area:
    # Case-insensitive match check
    filtered = queryset.filter(departamento__iexact=user.area)
    print(f"Vehicles matching area '{user.area}' (iexact): {filtered.count()}")
    for v in filtered:
        print(f" - {v.patente} ({v.departamento})")
else:
    print("User has no area, sees all vehicles.")
