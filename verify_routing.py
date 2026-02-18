
import os
import django
from django.conf import settings

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gestiongaraje.settings')
django.setup()

from garaje.models import Usuario_ClaveUnica, Vehiculo, Solicitud
from django.utils import timezone

def verify_routing():
    print("Testing Request Routing Logic...")
    
    # Setup Data
    try:
        # 1. Create Vehicles in different areas
        v_dideco, _ = Vehiculo.objects.get_or_create(patente='DID001', defaults={
            'marca':'Test', 'modelo':'Car', 'año':2020, 'departamento':'DIDECO', 'tasacion':1
        })
        v_security, _ = Vehiculo.objects.get_or_create(patente='SEC001', defaults={
            'marca':'Test', 'modelo':'Patrol', 'año':2020, 'departamento':'Seguridad Ciudadana', 'tasacion':1
        })
        
        # 2. Create Representatives
        rep_dideco, _ = Usuario_ClaveUnica.objects.get_or_create(rut='1-1', defaults={
            'nombre':'Rep Dideco', 'rol':'Funcionario-representante', 'area':'DIDECO', 'correo':'d@t.com'
        })
        rep_security, _ = Usuario_ClaveUnica.objects.get_or_create(rut='2-2', defaults={
            'nombre':'Rep Security', 'rol':'Funcionario-representante', 'area':'Seguridad Ciudadana', 'correo':'s@t.com'
        })
        
        # 3. Create Request for DIDECO vehicle
        req_dideco = Solicitud.objects.create(
            usuario_solicita=rep_dideco, # It doesn't matter who asks, matters which vehicle
            vehiculo_solicita=v_dideco,
            fecha=timezone.now().date(),
            hora_salida=timezone.now().time(),
            hora_llegada=timezone.now().time(),
            destino='Test',
            tarea='Testing',
            estado='PENDIENTE'
        )
        
        print(f"Created Request {req_dideco.id} for Vehicle {v_dideco.patente} (Dept: {v_dideco.departamento})")
        
        # 4. Test Filtering Logic (Simulate view query)
        
        # DIDECO Rep View
        dideco_view = Solicitud.objects.filter(
            estado='PENDIENTE',
            vehiculo_solicita__departamento=rep_dideco.area
        )
        if req_dideco in dideco_view:
            print("PASS: DIDECO Rep sees DIDECO request.")
        else:
            print(f"FAIL: DIDECO Rep DOES NOT see request. User Area: '{rep_dideco.area}', Veh Dept: '{v_dideco.departamento}'")

        # Security Rep View
        sec_view = Solicitud.objects.filter(
            estado='PENDIENTE',
            vehiculo_solicita__departamento=rep_security.area
        )
        if req_dideco not in sec_view:
            print("PASS: Security Rep does NOT see DIDECO request.")
        else:
            print("FAIL: Security Rep SEES DIDECO request incorrectly.")
            
        # Admin View (All)
        admin_view = Solicitud.objects.all()
        if req_dideco in admin_view:
             print("PASS: Admin sees request.")
        else:
             print("FAIL: Admin does not see request.")
             
        # Cleanup
        req_dideco.delete()
        # v_dideco.delete() 
        # v_security.delete()
        
    except Exception as e:
        print(f"ERROR: {e}")

if __name__ == "__main__":
    verify_routing()
