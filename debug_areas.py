import os
import django
import sys

sys.stdout.reconfigure(encoding='utf-8')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestiongaraje.settings')
django.setup()

from garaje.models import Usuario_ClaveUnica, Vehiculo

print("--- DEBUG: User Areas vs Vehicle Departments ---")

# 1. Check Users
print("\n[USERS]")
users = Usuario_ClaveUnica.objects.all()
for u in users:
    print(f"User: {u.nombre} - Role: {u.rol} - Area: '{u.area}' - Rep: {u.es_representante}")

# 2. Check Vehicles
print("\n[VEHICLES (Available)]")
vehiculos = Vehiculo.objects.filter(estado='DISPONIBLE')
for v in vehiculos:
    print(f"Vehicle: {v.patente} - Dept: '{v.departamento}'")

# 3. Specific Check for 'seba'
print("\n[MATCH CHECK FOR 'seba']")
seba = Usuario_ClaveUnica.objects.filter(nombre='seba').first()
if seba:
    matches = Vehiculo.objects.filter(estado='DISPONIBLE', departamento=seba.area)
    print(f"User 'seba' (Area: '{seba.area}') sees {matches.count()} vehicles.")
    if matches.count() == 0:
        print(" -> MISMATCH: No vehicles found for this user's area.")
else:
    print("User 'seba' not found.")
