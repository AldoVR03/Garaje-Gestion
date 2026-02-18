import os
import django
import sys

sys.stdout.reconfigure(encoding='utf-8')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestiongaraje.settings')
django.setup()

from garaje.models import Usuario_ClaveUnica, Vehiculo

# 1. Update Seba to DIDECO
seba = Usuario_ClaveUnica.objects.get(nombre='seba')
seba.area = 'DIDECO'
seba.save()
print(f"Updated User seba to Area: {seba.area}")

# 2. Verify Match
matches = Vehiculo.objects.filter(estado='DISPONIBLE', departamento='DIDECO').count()
print(f"User seba can now see {matches} vehicles in DIDECO.")
