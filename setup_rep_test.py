import os
import django
import sys

sys.stdout.reconfigure(encoding='utf-8')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestiongaraje.settings')
django.setup()

from garaje.models import Usuario_ClaveUnica, Vehiculo

# 1. Promote 'seba' to Representative
try:
    seba = Usuario_ClaveUnica.objects.get(nombre='seba') # Assuming 'seba' exists from previous logs
    seba.es_representante = True
    seba.area = 'Operations' # Set an area
    seba.save()
    print(f"Updated {seba.nombre} to Representative of {seba.area}")
except Usuario_ClaveUnica.DoesNotExist:
    print("User 'seba' not found.")

# 2. Assign a vehicle to 'Operations'
try:
    vehiculo = Vehiculo.objects.first()
    if vehiculo:
        vehiculo.departamento = 'Operations'
        vehiculo.save()
        print(f"Updated Vehicle {vehiculo.patente} to department 'Operations'")
except Exception as e:
    print(f"Error updating vehicle: {e}")
