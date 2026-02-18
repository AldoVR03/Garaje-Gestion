import os
import django
import sys

sys.stdout.reconfigure(encoding='utf-8')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestiongaraje.settings')
django.setup()

from garaje.models import Usuario_ClaveUnica

u1 = Usuario_ClaveUnica.objects.filter(nombre='seba').first()
u2 = Usuario_ClaveUnica.objects.filter(nombre='wiliam').first()

if u1:
    print(f"User 1: {u1.nombre} (ID: {u1.id}) - RUT: {u1.rut} - Email: {u1.correo}")
else:
    print("User 'seba' not found.")

if u2:
    print(f"User 2: {u2.nombre} (ID: {u2.id}) - RUT: {u2.rut} - Email: {u2.correo}")
else:
    print("User 'wiliam' not found.")
