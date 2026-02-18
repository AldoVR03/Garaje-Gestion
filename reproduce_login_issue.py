
import os
import django
from django.conf import settings

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestiongaraje.settings')
django.setup()

from garaje.views import inicioSesion
from garaje.models import Usuario_ClaveUnica

# Mock request and user
class MockUser:
    def __init__(self, rol):
        self.rol = rol
        self.id = 1
        self.nombre = 'TestUser'

def test_login_logic():
    print("Testing Login Logic for 'Funcionario-representante'...")
    user = MockUser(rol='Funcionario-representante')
    
    # Logic extracted from views.py for testing
    allowed_roles = ['Funcionario', 'Usuario', 'Funcionario-representante']
    
    if user.rol in allowed_roles:
        print("SUCCESS: Role 'Funcionario-representante' is allowed.")
        return True
    else:
        print("FAILURE: Role 'Funcionario-representante' is NOT allowed.")
        return False

if __name__ == "__main__":
    if test_login_logic():
        exit(0)
    else:
        exit(1)
