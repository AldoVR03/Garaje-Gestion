"""
Comando de management para hashear las claves de todos los usuarios existentes
que aún no tienen clave_hash asignada.

Clave inicial = nombre del usuario (el admin debe cambiarla luego).

Uso:
    python manage.py hashear_claves
    python manage.py hashear_claves --forzar   (sobrescribe los hashes existentes)
"""
from django.core.management.base import BaseCommand
from django.contrib.auth.hashers import make_password
from garaje.models import Usuario_ClaveUnica


class Command(BaseCommand):
    help = 'Hashea las claves de usuarios existentes usando su nombre como clave inicial.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--forzar',
            action='store_true',
            help='Sobrescribe hashes existentes (usa con precaución).',
        )

    def handle(self, *args, **options):
        forzar = options['forzar']
        usuarios = Usuario_ClaveUnica.objects.all()
        actualizados = 0
        omitidos = 0

        for u in usuarios:
            if u.clave_hash and not forzar:
                omitidos += 1
                continue
            # Clave inicial = nombre del usuario
            u.clave_hash = make_password(u.nombre)
            u.save(update_fields=['clave_hash'])
            actualizados += 1
            self.stdout.write(f'  ✔ {u.rut} — clave inicial: nombre del usuario')

        self.stdout.write(self.style.SUCCESS(
            f'\nListo: {actualizados} usuarios actualizados, {omitidos} omitidos (ya tenían clave).'
        ))
        if actualizados > 0:
            self.stdout.write(self.style.WARNING(
                '⚠  Recuerda: la clave inicial de cada usuario es su NOMBRE. '
                'El administrador debe cambiarlas.'
            ))
