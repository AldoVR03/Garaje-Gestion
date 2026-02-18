
import os
import django
from django.test import RequestFactory
from django.urls import reverse
from django.conf import settings
from django.contrib.sessions.middleware import SessionMiddleware

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestiongaraje.settings')
django.setup()

from garaje import views
from garaje.models import Usuario_ClaveUnica

def setup_request(request, user):
    middleware = SessionMiddleware(lambda x: None)
    middleware.process_request(request)
    request.session.save()
    request.session['usuario_id'] = user.id

def test_interface_separation():
    print("Testing Interface Separation for Representative...")
    factory = RequestFactory()
    
    # Mock User
    user_rep = Usuario_ClaveUnica(id=1, nombre='RepUser', rol='Funcionario-representante', rut='1-9')
    user_func = Usuario_ClaveUnica(id=2, nombre='FuncUser', rol='Funcionario', rut='2-7')
    
    # 1. Test Redirect in inicioSesion (Conceptual, as we can't easily mock POST login flow fully here without DB, 
    # but we can check the redirection logic if we extracted it, or trust the view code we wrote.)
    # Let's test the Home View access control instead.
    
    # 2. Test accessing homeRepresentante
    print("-> Testing homeRepresentante access...")
    req_home_rep = factory.get(reverse('garaje:homeRepresentante'))
    setup_request(req_home_rep, user_rep)
    
    # We need to mock get_object_or_404 or ensure user exists in DB.
    # Since we can't easily rely on DB state in this script without complex setup, 
    # we will rely on checking the VIEW CODE logic by inspecting the view function source/behavior? 
    # No, that's static analysis. 
    # Let's try to actually run it if the DB allows (using SQLite file).
    # Assuming ID 1 exists or we can create a temp user.
    
    try:
        # Create temp user
        user_rep_db, created = Usuario_ClaveUnica.objects.get_or_create(rut='99.999.999-K', defaults={
            'nombre': 'TempRep', 'rol': 'Funcionario-representante', 'correo': 'rep@test.com'
        })
        user_func_db, created = Usuario_ClaveUnica.objects.get_or_create(rut='88.888.888-K', defaults={
            'nombre': 'TempFunc', 'rol': 'Funcionario', 'correo': 'func@test.com'
        })
        
        # Test 1: Rep accessing Home Rep
        req = factory.get(reverse('garaje:homeRepresentante'))
        setup_request(req, user_rep_db)
        resp = views.homeRepresentante(req)
        if resp.status_code == 200:
             print("PASS: Representative can access homeRepresentante.")
        else:
             print(f"FAIL: Representative cannot access homeRepresentante. Status: {resp.status_code}")

        # Test 2: Func accessing Home Rep (Should redirect)
        req = factory.get(reverse('garaje:homeRepresentante'))
        setup_request(req, user_func_db)
        resp = views.homeRepresentante(req)
        if resp.status_code == 302:
             print("PASS: Funcionario is redirected away from homeRepresentante.")
        else:
             print(f"FAIL: Funcionario accessed homeRepresentante. Status: {resp.status_code}")

        # Test 3: Rep accessing Home Func (Should redirect)
        req = factory.get(reverse('garaje:homeFuncionario'))
        setup_request(req, user_rep_db)
        resp = views.homeFuncionario(req)
        if resp.status_code == 302:
             print("PASS: Representative is redirected away from homeFuncionario.")
             # Double check where it redirects? Usually to 'inicio'
        else:
             print(f"FAIL: Representative accessed homeFuncionario. Status: {resp.status_code}")
             
        # Cleanup
        # user_rep_db.delete()
        # user_func_db.delete()
        
    except Exception as e:
        print(f"ERROR: Could not run DB tests: {e}")

if __name__ == "__main__":
    test_interface_separation()
