import os
import django
import sys

# Setup Django environment
sys.path.append('c:\\Users\\elpal\\Desktop\\Garaje\\gestion-garaje\\gestiongaraje')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestiongaraje.settings')
django.setup()

from garaje.models import Usuario_ClaveUnica

users = Usuario_ClaveUnica.objects.all()
with open('users_dump.txt', 'w', encoding='utf-8') as f:
    for u in users:
        f.write(f"RUT: '{u.rut}' | Nombre (Clave): '{u.nombre}' | Rol: '{u.rol}'\n")
print("Done writing to users_dump.txt")
