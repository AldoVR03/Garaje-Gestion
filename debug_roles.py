import os
import django
import sys

# Force utf-8 for stdout if needed, but better write to file directly
sys.stdout.reconfigure(encoding='utf-8')

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestiongaraje.settings')
django.setup()

from garaje.models import Usuario_ClaveUnica

with open('roles_dump_utf8.txt', 'w', encoding='utf-8') as f:
    f.write("--- Usuarios y Roles ---\n")
    users = Usuario_ClaveUnica.objects.all()
    for u in users:
        f.write(f"User: {u.nombre} (RUT: {u.rut}) - Role: {u.rol}\n")
    print("Dump written to roles_dump_utf8.txt")
