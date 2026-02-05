from django.shortcuts import render, redirect, get_object_or_404
from .models import Usuario_ClaveUnica, Vehiculo, Documento, Factura_combustible
from .forms import UsuarioForm, VehiculoForm, DocumentoForm, FacturaCombustibleForm

def inicioSesion(request):
    mensaje = None
    if request.method == 'POST':
        rut_ingresado = request.POST.get('rut')
        clave_ingresada = request.POST.get('clave') # Simulating password input
        
        try:
            usuario = Usuario_ClaveUnica.objects.get(rut=rut_ingresado)
            # SIMULATION: Validating name as the password
            if usuario.nombre == clave_ingresada:
                if usuario.rol == 'Admin':
                    return redirect('garaje:homeAdmin')
                else:
                    mensaje = "Acceso denegado: No tienes rol de Admin"
            else:
                mensaje = "Clave incorrecta" # Updated error message
        except Usuario_ClaveUnica.DoesNotExist:
            mensaje = "RUN no registrado" # Updated error message
    else:
        form = UsuarioForm() # Keeping form instantiation just in case, though unused in new template

    return render(request, 'inicioSesion.html',{
        'mensaje': mensaje
    })

from django.utils import timezone
from datetime import timedelta
from django.db.models import Sum, Count
from .models import Mantencion

def homeAdmin(request):
    documentos = Documento.objects.all()
    alertas = []
    now = timezone.now()
    threshold = now + timedelta(days=30)

    # Alerts Logic
    for doc in documentos:
        def check_date(date_val, doc_name):
            if date_val:
                owner = doc.vehiculo.propietario
                patente = doc.vehiculo.patente
                if date_val < now:
                    alertas.append({
                        'vehiculo': patente,
                        'propietario': owner, # Added owner
                        'tipo': doc_name,
                        'fecha': date_val,
                        'estado': 'VENCIDO',
                        'clase': 'vencido', 
                        'color': '#ffcccc' 
                    })
                elif date_val <= threshold:
                    alertas.append({
                        'vehiculo': patente,
                        'propietario': owner, # Added owner
                        'tipo': doc_name,
                        'fecha': date_val,
                        'estado': 'POR VENCER',
                        'clase': 'por-vencer',
                        'color': '#fff3cd'
                    })

        check_date(doc.fecha_vencimiento_circulacion, 'Permiso de Circulación')
        check_date(doc.fecha_vencimiento_revision, 'Revisión Técnica')
        check_date(doc.fecha_vencimiento_seguro, 'Seguro Obligatorio')

    # Sort alerts
    alertas.sort(key=lambda x: (x['estado'] != 'VENCIDO', x['fecha']))

    # Dashboard Stats
    # 1. Vehicle with most fuel consumption
    max_consumo = Factura_combustible.objects.values('vehiculo__patente').annotate(total_litros=Sum('litros')).order_by('-total_litros').first()
    
    # 2. Vehicle with most maintenances
    max_mantencion = Mantencion.objects.values('vehiculo__patente').annotate(total_mantenciones=Count('id')).order_by('-total_mantenciones').first()

    # 3. Vehicles unavailable for > 1 week
    one_week_ago = now - timedelta(days=7)
    vehiculos_no_disponibles = Vehiculo.objects.filter(estado='NO_DISPONIBLE', fecha_cambio_estado__lte=one_week_ago)

    return render(request, 'homeAdmin.html', {
        'alertas': alertas,
        'max_consumo': max_consumo,
        'max_mantencion': max_mantencion,
        'vehiculos_no_disponibles': vehiculos_no_disponibles
    })

def admin_vehiculos(request):
    if request.method == 'POST':
        form = VehiculoForm(request.POST) 
        if form.is_valid():
            form.save()
            return redirect('garaje:admin_vehiculos')
    else:
        form = VehiculoForm()

    vehiculos = Vehiculo.objects.all()
    return render(request, 'adminVehiculo.html', {
        'vehiculos': vehiculos, 
        'form' : form
        })

def editar_vehiculo(request, id):
    vehiculo = get_object_or_404(Vehiculo, id=id)
    if request.method == 'POST':
        form = VehiculoForm(request.POST, instance=vehiculo)
        if form.is_valid():
            form.save()
            return redirect('garaje:admin_vehiculos')
    else:
        form = VehiculoForm(instance=vehiculo)
    
    return render(request, 'editarVehiculo.html', {'form': form, 'vehiculo': vehiculo})

def eliminar_vehiculo(request, id):
    vehiculo = get_object_or_404(Vehiculo, id=id)
    if request.method == 'POST':
        vehiculo.delete()
        return redirect('garaje:admin_vehiculos')
    return render(request, 'eliminarVehiculo.html', {'vehiculo': vehiculo})

def cambiar_estado_vehiculo(request, id):
    vehiculo = get_object_or_404(Vehiculo, id=id)
    if request.method == 'POST':
        if vehiculo.estado == 'DISPONIBLE':
            vehiculo.estado = 'NO_DISPONIBLE'
        else:
            vehiculo.estado = 'DISPONIBLE'
        vehiculo.fecha_cambio_estado = timezone.now() # Update timestamp
        vehiculo.save()
        return redirect('garaje:admin_vehiculos')
    return redirect('garaje:admin_vehiculos')

def admin_mantenciones(request):
    mantenciones = Mantencion.objects.all().order_by('-fecha')
    return render(request, 'adminMantenciones.html', {'mantenciones': mantenciones})

def reporte_combustible(request):
    vehiculos = Vehiculo.objects.all()
    reporte = None
    total_monto = 0
    total_litros = 0
    filtros = {
        'vehiculo_id': 'all',
        'tipo_fecha': 'mes',
        'fecha': timezone.now().strftime('%Y-%m-%d')
    }

    if request.method == 'GET' and 'vehiculo_id' in request.GET: # Check if filters are applied
        vehiculo_id = request.GET.get('vehiculo_id')
        tipo_fecha = request.GET.get('tipo_fecha')
        fecha_str = request.GET.get('fecha')
        
        filtros = {
            'vehiculo_id': vehiculo_id,
            'tipo_fecha': tipo_fecha,
            'fecha': fecha_str
        }

        reporte = Factura_combustible.objects.all().order_by('-fecha_factura')

        # Filter by Vehicle
        if vehiculo_id and vehiculo_id != 'all':
            reporte = reporte.filter(vehiculo_id=vehiculo_id)

        # Filter by Date
        if fecha_str:
            try:
                fecha_dt = timezone.datetime.strptime(fecha_str, '%Y-%m-%d').date()
                if tipo_fecha == 'dia':
                    reporte = reporte.filter(fecha_factura=fecha_dt)
                elif tipo_fecha == 'semana':
                    start_week = fecha_dt - timedelta(days=fecha_dt.weekday())
                    end_week = start_week + timedelta(days=6)
                    reporte = reporte.filter(fecha_factura__range=[start_week, end_week])
                elif tipo_fecha == 'mes':
                    reporte = reporte.filter(fecha_factura__year=fecha_dt.year, fecha_factura__month=fecha_dt.month)
                elif tipo_fecha == 'año':
                    reporte = reporte.filter(fecha_factura__year=fecha_dt.year)
            except ValueError:
                pass # Invalid date format, ignore date filter

        # Aggregation
        totals = reporte.aggregate(Sum('monto'), Sum('litros'))
        total_monto = totals['monto__sum'] or 0
        total_litros = totals['litros__sum'] or 0

    return render(request, 'reporteCombustible.html', {
        'vehiculos': vehiculos,
        'reporte': reporte,
        'total_monto': total_monto,
        'total_litros': total_litros,
        'filtros': filtros
    })

def subir_documentos(request, id):
    vehiculo = get_object_or_404(Vehiculo, id=id)
    
    # Check if documents already exist for this vehicle
    documento = Documento.objects.filter(vehiculo=vehiculo).first()

    if request.method == 'POST':
        if documento:
            form = DocumentoForm(request.POST, request.FILES, instance=documento)
        else:
            form = DocumentoForm(request.POST, request.FILES)
        
        if form.is_valid():
            doc = form.save(commit=False)
            doc.vehiculo = vehiculo
            doc.save()
            return redirect('garaje:admin_vehiculos')
    else:
        if documento:
            form = DocumentoForm(instance=documento)
        else:
            form = DocumentoForm()

    return render(request, 'subirDocumentos.html', {'form': form, 'vehiculo': vehiculo})

def admin_usuario(request):
    if request.method == 'POST':
        form = UsuarioForm(request.POST) 
        if form.is_valid():
            form.save()
            return redirect('garaje:admin_usuario')
    else:
        form = UsuarioForm()

    from .models import Vehiculo_Asignado
    usuario = Usuario_ClaveUnica.objects.exclude(rol='Admin')
    
    # Get vehicle assignments for each user
    usuarios_con_vehiculos = []
    for u in usuario:
        vehiculos_asignados = Vehiculo_Asignado.objects.filter(usuario=u).select_related('vehiculo')
        usuarios_con_vehiculos.append({
            'usuario': u,
            'vehiculos': vehiculos_asignados
        })
    
    return render(request, 'adminUsuario.html', {
        'usuarios_con_vehiculos': usuarios_con_vehiculos, 
        'form' : form
        })

def editar_usuario(request, id):
    usuarios = get_object_or_404(Usuario_ClaveUnica, id=id)
    
    # Get all vehicles and currently assigned vehicles
    from .models import Vehiculo_Asignado
    vehiculos_disponibles = Vehiculo.objects.filter(estado='DISPONIBLE')  # Only available vehicles
    vehiculos_asignados = Vehiculo_Asignado.objects.filter(usuario=usuarios)
    vehiculos_asignados_ids = list(vehiculos_asignados.values_list('vehiculo_id', flat=True))
    
    if request.method == 'POST':
        # Check if it's a vehicle assignment request
        if 'assign_vehicle' in request.POST:
            vehiculo_id = request.POST.get('vehiculo_id')
            if vehiculo_id:
                vehiculo = get_object_or_404(Vehiculo, id=vehiculo_id)
                # Check if already assigned
                if not Vehiculo_Asignado.objects.filter(usuario=usuarios, vehiculo=vehiculo).exists():
                    Vehiculo_Asignado.objects.create(usuario=usuarios, vehiculo=vehiculo, designado=True)
            return redirect('garaje:editar_usuario', id=id)
        
        # Check if it's an unassignment request
        elif 'unassign_vehicle' in request.POST:
            vehiculo_id = request.POST.get('vehiculo_id')
            if vehiculo_id:
                Vehiculo_Asignado.objects.filter(usuario=usuarios, vehiculo_id=vehiculo_id).delete()
            return redirect('garaje:editar_usuario', id=id)
        
        # Otherwise, it's a regular form update
        else:
            form = UsuarioForm(request.POST, instance=usuarios)
            if form.is_valid():
                form.save()
                return redirect('garaje:admin_usuario')
    else:
        form = UsuarioForm(instance=usuarios)
    
    return render(request, 'editarUsuario.html', {
        'form': form,
        'usuarios': usuarios,
        'vehiculos_disponibles': vehiculos_disponibles,
        'vehiculos_asignados_ids': vehiculos_asignados_ids,
        'vehiculos_asignados': vehiculos_asignados
    })

def eliminar_usuario(request, id):
    usuario = get_object_or_404(Usuario_ClaveUnica, id=id)
    if request.method == 'POST':
        usuario.delete()
        return redirect('garaje:admin_usuario')
    return render(request, 'eliminarUsuario.html', {'usuario': usuario})

def admin_combustible(request):
    if request.method == 'POST':
        form = FacturaCombustibleForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect('garaje:admin_combustible')
    else:
        form = FacturaCombustibleForm()

    facturas = Factura_combustible.objects.all().order_by('-fecha_factura')
    return render(request, 'adminCombustible.html', {
        'facturas': facturas,
        'form': form
    })
