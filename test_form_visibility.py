import os
import django
import sys

sys.stdout.reconfigure(encoding='utf-8')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestiongaraje.settings')
django.setup()

from garaje.models import Usuario_ClaveUnica, Vehiculo
from garaje.forms import SolicitudForm

print("--- Testing SolicitudForm Visibility ---")
user = Usuario_ClaveUnica.objects.get(nombre='seba')
print(f"User: {user.nombre}, Area: '{user.area}'")

# Instantiate form with user
form = SolicitudForm(user=user)
qs = form.fields['vehiculo_solicita'].queryset

print(f"Vehicles in Form: {qs.count()}")
for v in qs:
    print(f" - {v.patente} ({v.departamento})")

total_available = Vehiculo.objects.filter(estado='DISPONIBLE').count()
if qs.count() == total_available:
    print("SUCCESS: User sees ALL available vehicles.")
else:
    print(f"FAILURE: User sees {qs.count()} but there are {total_available} available.")
