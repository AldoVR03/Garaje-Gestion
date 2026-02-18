import os
import django
import sys

sys.stdout.reconfigure(encoding='utf-8')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestiongaraje.settings')
django.setup()

from garaje.models import Usuario_ClaveUnica

print("--- Comparing Users ---")
u1 = Usuario_ClaveUnica.objects.get(nombre='seba')
u2 = Usuario_ClaveUnica.objects.get(nombre='wiliam')

print(f"Seba:   ID={u1.id}, RUT='{u1.rut}', Rol='{u1.rol}'")
print(f"Wiliam: ID={u2.id}, RUT='{u2.rut}', Rol='{u2.rol}'")

if u1.rut == u2.rut:
    print("CRITICAL: RUT COLLISION DETECTED")
else:
    print("RUTs are distinct.")
