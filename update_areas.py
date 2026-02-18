import os
import django
import sys

sys.stdout.reconfigure(encoding='utf-8')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestiongaraje.settings')
django.setup()

from garaje.models import Vehiculo

# Update some vehicles to DIDECO and Seguridad Ciudadana
count = 0
for v in Vehiculo.objects.all():
    if count % 2 == 0:
        v.departamento = 'DIDECO'
    else:
        v.departamento = 'Seguridad Ciudadana'
    v.save()
    print(f"Updated {v.patente} to {v.departamento}")
    count += 1
