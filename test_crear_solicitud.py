
import os
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestiongaraje.settings')
django.setup()

from garaje.forms import SolicitudForm
from garaje.models import Usuario_ClaveUnica, Vehiculo

def test_form_init():
    print("Testing SolicitudForm initialization...")
    
    user = Usuario_ClaveUnica(nombre="TestUser", rol="Funcionario")
    # Simulate POST data
    data = {'some': 'data'}
    
    try:
        # This was crashing because 'user' was being passed as a positional arg or conflicting
        # The correct usage in view is: SolicitudForm(request.POST, user=usuario)
        form = SolicitudForm(data, user=user)
        print("SUCCESS: SolicitudForm initialized correctly with data and user.")
        return True
    except TypeError as e:
        print(f"FAILURE: SolicitudForm crashed with TypeError: {e}")
        return False
    except Exception as e:
        print(f"FAILURE: SolicitudForm crashed with Exception: {e}")
        return False

if __name__ == "__main__":
    if test_form_init():
        exit(0)
    else:
        exit(1)
