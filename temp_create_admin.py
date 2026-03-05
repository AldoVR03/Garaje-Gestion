import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestiongaraje.settings')
django.setup()

from garaje.models import Usuario_ClaveUnica
from django.contrib.auth.hashers import make_password

rut = "21.272.226-k"
clave = "Admin123"

usuario = Usuario_ClaveUnica.objects.filter(rut=rut).first()

if usuario:
    print(f"Usuario {rut} ya existe. Actualizando contraseña a '{clave}'...")
    usuario.clave_hash = make_password(clave)
    # Ensure role is Admin just in case
    if usuario.rol != 'Admin':
         print(f"Cambiando rol de '{usuario.rol}' a 'Admin'...")
         usuario.rol = 'Admin'
    usuario.save()
    print("Contraseña actualizada correctamente.")
else:
    print(f"Usuario {rut} no existe. Creando nuevo usuario administrador...")
    usuario = Usuario_ClaveUnica.objects.create(
        rut=rut,
        correo=f"admin_{rut.replace('.', '').replace('-', '')}@tocopilla.cl",
        rol='Admin',
        nombre="Administrador Garaje",
        clave_hash=make_password(clave)
    )
    print("Usuario creado correctamente.")
