from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from .models import Usuario_ClaveUnica, Vehiculo, Documento, Solicitud, Registro
from .forms import UsuarioForm, VehiculoForm, DocumentoForm

def inicioSesion(request):
    mensaje = None
    if request.method == 'POST':
        rut_ingresado = request.POST.get('rut')
        clave_ingresada = request.POST.get('clave') # Simulating password input
        
        # 1. Normalize (Clean) RUT: remove dots and lowercase
        rut_limpio = rut_ingresado.replace('.', '').replace(' ', '').lower() if rut_ingresado else ''
        
        # 2. Format with dots (e.g. 12.345.678-9)
        rut_formateado = ''
        if '-' in rut_limpio:
            parte_num, dv = rut_limpio.split('-', 1)
            # Add dots to number part
            parte_num_con_puntos = "{:,}".format(int(parte_num)).replace(',', '.')
            rut_formateado = f"{parte_num_con_puntos}-{dv}"
            
        print(f"DEBUG LOGIN: Buscando RUT en variantes: ['{rut_ingresado}', '{rut_limpio}', '{rut_formateado}']")
        
        # Try to find user matching ANY of the formats
        # We filter by a list of potential formats to catch however it is stored in DB
        lista_formatos = [rut_ingresado, rut_limpio.lower(), rut_formateado.lower()]
        # Remove duplicates and empties
        lista_formatos = list(set([f for f in lista_formatos if f]))
        
        usuario = Usuario_ClaveUnica.objects.filter(rut__in=lista_formatos).first()

        try:
            if usuario:
                print(f"DEBUG LOGIN: Usuario encontrado: {usuario.nombre} ({usuario.rut}), Rol: '{usuario.rol}'")
            
                # SIMULATION: Validating name as the password
                if usuario.nombre == clave_ingresada:
                    print("DEBUG LOGIN: Clave correcta")
                    if usuario.rol == 'Admin':
                        return redirect('garaje:homeAdmin')
                    elif usuario.rol == 'Guardia':
                        print("DEBUG LOGIN: Redirigiendo a homeGuardia")
                        request.session['usuario_id'] = usuario.id
                        return redirect('garaje:homeGuardia')
                    elif usuario.rol in ['Funcionario', 'Usuario']: 
                        print("DEBUG LOGIN: Redirigiendo a homeFuncionario")
                        # Save user id in session to track who is logged in
                        request.session['usuario_id'] = usuario.id
                        return redirect('garaje:homeFuncionario')
                    elif usuario.rol == 'Funcionario-representante':
                        print("DEBUG LOGIN: Redirigiendo a homeRepresentante")
                        request.session['usuario_id'] = usuario.id
                        return redirect('garaje:homeRepresentante')
                    else:
                        print(f"DEBUG LOGIN: Rol no reconocido: '{usuario.rol}'")
                        mensaje = f"Acceso denegado: Rol '{usuario.rol}' no reconocido"
                else:
                    print(f"DEBUG LOGIN: Clave incorrecta. Esperaba '{usuario.nombre}'")
                    mensaje = "Clave incorrecta" # Updated error message
            else:
                 print("DEBUG LOGIN: Usuario no existe en base de datos")
                 raise Usuario_ClaveUnica.DoesNotExist
                 
        except Usuario_ClaveUnica.DoesNotExist:
            print(f"DEBUG LOGIN: No se encontró usuario para RUTs: {lista_formatos}")
            mensaje = "RUN no registrado" # Updated error message
            mensaje = "RUN no registrado" # Updated error message
    else:
        form = UsuarioForm() # Keeping form instantiation just in case, though unused in new template

    return render(request, 'inicioSesion.html',{
        'mensaje': mensaje
    })

def homeFuncionario(request):
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return redirect('garaje:inicio')
    
    usuario = get_object_or_404(Usuario_ClaveUnica, id=usuario_id)

    if usuario.rol not in ['Funcionario', 'Usuario']:
         return redirect('garaje:inicio')

    solicitudes = Solicitud.objects.filter(usuario_solicita=usuario).order_by('-id')
    
    from .forms import SolicitudForm
    form = SolicitudForm(user=usuario)

    return render(request, 'homeFuncionario.html', {
        'usuario': usuario,
        'solicitudes': solicitudes,
        'form': form
    })

def homeRepresentante(request):
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return redirect('garaje:inicio')
    
    usuario = get_object_or_404(Usuario_ClaveUnica, id=usuario_id)

    if usuario.rol != 'Funcionario-representante':
         return redirect('garaje:inicio')

    solicitudes = Solicitud.objects.filter(usuario_solicita=usuario).order_by('-id')
    
    from .forms import SolicitudForm
    form = SolicitudForm(user=usuario)

    return render(request, 'homeRepresentante.html', {
        'usuario': usuario,
        'solicitudes': solicitudes,
        'form': form
    })

def gestionar_solicitudes_area(request):
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return redirect('garaje:inicio')
    
    usuario = get_object_or_404(Usuario_ClaveUnica, id=usuario_id)
    
    # Security check: ONLY Funcionario-representante
    if usuario.rol != 'Funcionario-representante':
        return redirect('garaje:inicio')

    # Logic to handle approval/rejection
    if request.method == 'POST':
        solicitud_id = request.POST.get('solicitud_id')
        accion = request.POST.get('accion')
        solicitud = get_object_or_404(Solicitud, id=solicitud_id)
        
        # Verify area match again for safety (using case-insensitive check if possible, or exact for now)
        if solicitud.vehiculo_solicita.departamento != usuario.area:
             print(f"SECURITY ALERT: User {usuario} tried to manage request {solicitud} from different area.")
             return redirect('garaje:gestionar_solicitudes_area')

        if accion == 'aprobar':
            solicitud.estado = 'APROBADO'
        elif accion == 'rechazar':
            solicitud.estado = 'RECHAZADO'
        solicitud.save()
        
        return redirect('garaje:gestionar_solicitudes_area')

    # Filter requests: PENDING and Matching Area
    if usuario.area:
        solicitudes = Solicitud.objects.filter(
            estado='PENDIENTE',
            vehiculo_solicita__departamento=usuario.area
        ).order_by('-id')
    else:
        solicitudes = []

    return render(request, 'gestionarSolicitudesArea.html', {
        'usuario': usuario,
        'solicitudes': solicitudes
    })

def vehiculos_funcionario(request):
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return redirect('garaje:inicio')
    
    usuario = get_object_or_404(Usuario_ClaveUnica, id=usuario_id)
    
    # Get all vehicles, excluding those with missing documentation
    vehiculos = Vehiculo.objects.exclude(estado='FALTA_DOCUMENTACION')
    
    # Get assignment info to show who has the vehicle
    from .models import Vehiculo_Asignado
    vehiculos_info = []
    
    for v in vehiculos:
        asignado_a = None
        usuario_uso = None
        
        asignacion = Vehiculo_Asignado.objects.filter(vehiculo=v).first()
        if asignacion:
            asignado_a = asignacion.usuario
            
        if v.estado == 'EN_USO':
            # Find the active request (EN_CURSO or POR_VALIDAR_LLEGADA)
            solicitud_activa = Solicitud.objects.filter(
                vehiculo_solicita=v,
                estado__in=['EN_CURSO', 'POR_VALIDAR_LLEGADA']
            ).order_by('-id').first()
            
            if solicitud_activa:
                usuario_uso = solicitud_activa.usuario_solicita
            
        vehiculos_info.append({
            'vehiculo': v,
            'asignado_a': asignado_a,
            'usuario_uso': usuario_uso
        })
        
    return render(request, 'vehiculosFuncionario.html', {
        'usuario': usuario,
        'vehiculos_info': vehiculos_info
    })

def vehiculos_representante(request):
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return redirect('garaje:inicio')
    
    usuario = get_object_or_404(Usuario_ClaveUnica, id=usuario_id)
    
    if usuario.rol != 'Funcionario-representante':
        return redirect('garaje:inicio')
    
    # Get all vehicles, excluding those with missing documentation
    vehiculos = Vehiculo.objects.exclude(estado='FALTA_DOCUMENTACION')
    
    # Get assignment info to show who has the vehicle
    from .models import Vehiculo_Asignado
    vehiculos_info = []
    
    for v in vehiculos:
        asignado_a = None
        usuario_uso = None
        
        # 1. Check Permanent Assignment
        asignacion = Vehiculo_Asignado.objects.filter(vehiculo=v).first()
        if asignacion:
            asignado_a = asignacion.usuario

        # 2. Check Active Usage (If EN_USO)
        if v.estado == 'EN_USO':
            # Find the active request (EN_CURSO or POR_VALIDAR_LLEGADA)
            solicitud_activa = Solicitud.objects.filter(
                vehiculo_solicita=v,
                estado__in=['EN_CURSO', 'POR_VALIDAR_LLEGADA']
            ).order_by('-id').first()
            
            if solicitud_activa:
                usuario_uso = solicitud_activa.usuario_solicita

        vehiculos_info.append({
            'vehiculo': v,
            'asignado_a': asignado_a,
            'usuario_uso': usuario_uso # New field
        })
        
    return render(request, 'vehiculosRepresentante.html', {
        'usuario': usuario,
        'vehiculos_info': vehiculos_info
    })

def crear_solicitud(request):
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return redirect('garaje:inicio')
        
    usuario = get_object_or_404(Usuario_ClaveUnica, id=usuario_id)
    
    # Determine template and success redirect based on role
    template_name = 'solicitarVehiculo.html'
    redirect_name = 'garaje:homeFuncionario'
    
    if usuario.rol == 'Funcionario-representante':
        template_name = 'solicitarVehiculo_representante.html'
        redirect_name = 'garaje:homeRepresentante'
    
    from .forms import SolicitudForm  # Local import to avoid circular dependency
    
    if request.method == 'POST':
        form = SolicitudForm(request.POST, user=usuario)
        if form.is_valid():
            solicitud = form.save(commit=False)
            solicitud.usuario_solicita = usuario
            solicitud.estado = 'PENDIENTE'
            solicitud.save()
            return redirect(redirect_name)
    else:
        # Pre-select vehicle if passed in URL
        vehiculo_id = request.GET.get('vehiculo_id')
        initial_data = {}
        if vehiculo_id:
            initial_data['vehiculo_solicita'] = vehiculo_id
            
        form = SolicitudForm(user=usuario, initial=initial_data)
        
    return render(request, template_name, {
        'form': form,
        'usuario': usuario
    })


from django.utils import timezone
from datetime import timedelta
from django.db.models import Sum, Count, F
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
    # 2. Vehicle with most maintenances
    max_mantencion = Mantencion.objects.values('vehiculo__patente').annotate(total_mantenciones=Count('id')).order_by('-total_mantenciones').first()

    # 3. Vehicles unavailable for > 1 week
    one_week_ago = now - timedelta(days=7)
    vehiculos_no_disponibles = Vehiculo.objects.filter(estado='NO_DISPONIBLE', fecha_cambio_estado__lte=one_week_ago)

    return render(request, 'homeAdmin.html', {
        'alertas': alertas,
        'max_mantencion': max_mantencion,
        'vehiculos_no_disponibles': vehiculos_no_disponibles
    })

def admin_vehiculos(request):
    vehiculos = Vehiculo.objects.all()
    
    if request.method == 'POST':
        form = VehiculoForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('garaje:admin_vehiculos')
    else:
        form = VehiculoForm()
        
    return render(request, 'adminVehiculo.html', {
        'vehiculos': vehiculos, 
        'form': form
    })

def crear_vehiculo(request):
    if request.method == 'POST':
        form = VehiculoForm(request.POST) 
        if form.is_valid():
            form.save()
            # If opened in new window, we might want to close it or redirect
            # For now, redirect to list seems safest, user can close tab
            return redirect('garaje:admin_vehiculos')
    else:
        form = VehiculoForm()

    return render(request, 'crearVehiculo.html', {'form': form})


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
        elif vehiculo.estado == 'NO_DISPONIBLE':
            # Check documentation before allowing to set to DISPONIBLE
            if vehiculo.check_documentacion():
                vehiculo.estado = 'DISPONIBLE'
            else:
                 # Logic in check_documentacion sets it to FALTA_DOCUMENTACION if missing
                 pass
        elif vehiculo.estado == 'FALTA_DOCUMENTACION':
            # Try to re-check
            if vehiculo.check_documentacion():
                vehiculo.estado = 'DISPONIBLE'
        
        vehiculo.fecha_cambio_estado = timezone.now() # Update timestamp
        vehiculo.save()
        return redirect('garaje:admin_vehiculos')
    return redirect('garaje:admin_vehiculos')

def admin_mantenciones(request):
    mantenciones = Mantencion.objects.all().order_by('-fecha')
    return render(request, 'adminMantenciones.html', {'mantenciones': mantenciones})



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
    # This view now only handles listing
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
    
    # Handle creation form
    if request.method == 'POST':
        form = UsuarioForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('garaje:admin_usuario')
    else:
        form = UsuarioForm()

    return render(request, 'adminUsuario.html', {
        'usuarios_con_vehiculos': usuarios_con_vehiculos,
        'form': form
    })

def crear_usuario(request):
    if request.method == 'POST':
        form = UsuarioForm(request.POST) 
        if form.is_valid():
            form.save()
            return redirect('garaje:admin_usuario')
    else:
        form = UsuarioForm()

    return render(request, 'crearUsuario.html', {'form': form})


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
                # Enforce 1-to-1: Remove any existing assignment for this user
                Vehiculo_Asignado.objects.filter(usuario=usuarios).delete()
                # Create the new assignment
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



def admin_solicitudes(request):
    # Filter mainly by Pending, but maybe show all?
    # Let's show all, ordered by pending first, then date
    solicitudes = Solicitud.objects.all().order_by('estado', '-fecha', '-hora_salida')
    return render(request, 'adminSolicitudes.html', {'solicitudes': solicitudes})

def gestionar_solicitud(request, id):
    solicitud = get_object_or_404(Solicitud, id=id)
    if request.method == 'POST':
        accion = request.POST.get('accion')
        if accion == 'aprobar':
            solicitud.estado = 'APROBADO'
        elif accion == 'rechazar':
            solicitud.estado = 'RECHAZADO'
        solicitud.save()
    return redirect('garaje:admin_solicitudes')

from django.db.models import Q

from django.template.loader import get_template
from django.http import HttpResponse
from xhtml2pdf import pisa

def _get_reporte_uso_context(request):
    # 1. Base Query: All "Used" requests (Not Pending, Not Rejected)
    # Includes Manual Exits which are EN_CURSO/FINALIZADO
    estados_validos = ['APROBADO', 'EN_CURSO', 'POR_VALIDAR_LLEGADA', 'FINALIZADO']
    solicitudes = Solicitud.objects.filter(estado__in=estados_validos).order_by('-fecha', '-hora_salida')
    
    # Initialize form with GET data
    form = ReporteUsoForm(request.GET)
    
    vehiculos = Vehiculo.objects.all()
    
    # Extract filter data if valid
    vehiculo_solicitado = None
    area_solicitada = None
    mes_solicitado = None
    anio_solicitado = None
    
    filtros_display = {}

    if form.is_valid():
        cleaned_data = form.cleaned_data
        vehiculo_solicitado = cleaned_data.get('vehiculo')
        area_solicitada = cleaned_data.get('area')
        mes_solicitado = cleaned_data.get('mes')
        anio_solicitado = cleaned_data.get('anio')

        # Filter Requests by Vehicle
        if vehiculo_solicitado:
             solicitudes = solicitudes.filter(vehiculo_solicita=vehiculo_solicitado)
             filtros_display['vehículo'] = vehiculo_solicitado.patente
        
        # Filter Requests AND Vehicles by Area
        if area_solicitada and area_solicitada != 'all':
             solicitudes = solicitudes.filter(vehiculo_solicita__departamento=area_solicitada)
             vehiculos = vehiculos.filter(departamento=area_solicitada)
             filtros_display['area'] = area_solicitada
             
        if mes_solicitado:
             solicitudes = solicitudes.filter(fecha__month=mes_solicitado)
             # Get month name for display could be an enhancement
             filtros_display['mes'] = mes_solicitado
             
        if anio_solicitado:
             solicitudes = solicitudes.filter(fecha__year=anio_solicitado)
             filtros_display['año'] = anio_solicitado
        
    # Stats
    total_viajes = solicitudes.count()
    
    # Most used vehicle (in filtered set)
    most_used = solicitudes.values('vehiculo_solicita__patente', 'vehiculo_solicita__marca', 'vehiculo_solicita__modelo').annotate(count=Count('id')).order_by('-count').first()
    
    # Calculate usage per vehicle for the Summary Table
    annotation_filter = Q(solicitud__estado__in=estados_validos)
    if mes_solicitado:
        annotation_filter &= Q(solicitud__fecha__month=mes_solicitado)
    if anio_solicitado:
        annotation_filter &= Q(solicitud__fecha__year=anio_solicitado)
        
    vehiculos_stats = vehiculos.annotate(
        num_viajes=Count('solicitud', filter=annotation_filter),
        distancia_total=Sum(F('solicitud__kilometraje_llegada') - F('solicitud__kilometraje_salida'), filter=annotation_filter)
    ).order_by('-num_viajes')

    return {
        'form': form,
        'solicitudes': solicitudes,
        'vehiculos_stats': vehiculos_stats,
        'total_viajes': total_viajes,
        'most_used': most_used,
        'filtros': filtros_display,
        'query_string': request.GET.urlencode()
    }

def reporte_uso(request):
    context = _get_reporte_uso_context(request)
    return render(request, 'reporteUso.html', context)

def reporte_uso_pdf(request):
    context = _get_reporte_uso_context(request)
    template_path = 'reporteUso_pdf.html'
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="reporte_uso.pdf"'
    template = get_template(template_path)
    html = template.render(context)
    
    # Create a PDF
    pisa_status = pisa.CreatePDF(
       html, dest=response)
       
    if pisa_status.err:
       return HttpResponse('We had some errors <pre>' + html + '</pre>')
    return response


from .forms import SolicitudForm, RegistroSalidaForm, ReporteUsoForm
from django.core.files.base import ContentFile

def iniciar_viaje(request, id):
    solicitud = get_object_or_404(Solicitud, id=id)
    
    if request.method == 'POST':
        form = RegistroSalidaForm(request.POST, request.FILES)
        if form.is_valid():
            registro = form.save(commit=False)
            registro.tipo_registro = 'SALIDA'
            now_local = timezone.localtime(timezone.now())
            registro.fecha_registro = now_local.date()
            registro.hora_registro = now_local.time()
            registro.vehiculo = solicitud.vehiculo_solicita
            registro.usuario = solicitud.usuario_solicita
            
            # Simulated Image Logic
            if not registro.imagen_panel:
                # Create a dummy image file
                dummy_content = b'Simulated Image Content'
                registro.imagen_panel.save('simulated_dashboard.txt', ContentFile(dummy_content), save=False)

            registro.save()
            
            # Update Vehicle Status to EN_USO
            vehiculo = solicitud.vehiculo_solicita
            vehiculo.estado = 'EN_USO'
            vehiculo.fecha_cambio_estado = timezone.now()
            vehiculo.save()
            
            # Update Solicitud Status to EN_CURSO
            solicitud.estado = 'EN_CURSO'
            solicitud.save()
            
            return redirect('garaje:homeFuncionario')
    else:
        form = RegistroSalidaForm()
        
    return render(request, 'iniciarViaje.html', {'solicitud': solicitud, 'form': form})


# Guardia Views
# @login_required removed
def homeGuardia(request):
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return redirect('garaje:inicio')
    
    usuario = get_object_or_404(Usuario_ClaveUnica, id=usuario_id)
    
    if usuario.rol != 'Guardia':
        return redirect('garaje:inicio')
    
    # Salidas Pendientes: APROBADO (Authorized to leave but haven't left yet)
    # The Guardia will now initiate the exit process.
    pendientes = Solicitud.objects.filter(estado='APROBADO').order_by('fecha', 'hora_salida')
    
    # Entradas Pendientes: EN_CURSO (Vehicles currently away) or POR_VALIDAR_LLEGADA (Legacy/Transition)
    # The Guardia will validate their return.
    entradas_pendientes = Solicitud.objects.filter(estado__in=['EN_CURSO', 'POR_VALIDAR_LLEGADA']).order_by('-fecha', '-hora_salida')

    return render(request, 'homeGuardia.html', {
        'usuario': usuario,
        'pendientes': pendientes,
        'entradas_pendientes': entradas_pendientes,
    })



def historial_salidas(request):
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return redirect('garaje:inicio')
        
    usuario = get_object_or_404(Usuario_ClaveUnica, id=usuario_id)
    
    # Base Query: All validated exits
    solicitudes = Solicitud.objects.filter(validado_salida=True).order_by('-fecha_salida_guardia')
    
    # Filtering
    fecha = request.GET.get('fecha')
    patente = request.GET.get('patente')
    
    if fecha:
        solicitudes = solicitudes.filter(fecha_salida_guardia__date=fecha)
    
    if patente:
        solicitudes = solicitudes.filter(vehiculo_solicita__patente__icontains=patente)

    return render(request, 'historialSalidas.html', {
        'usuario': usuario,
        'solicitudes': solicitudes,
        'filtros': {'fecha': fecha, 'patente': patente}
    })

def validar_salida(request, id):
    if not request.session.get('usuario_id'):
        return redirect('garaje:inicio')
    solicitud = get_object_or_404(Solicitud, id=id)
    
    if request.method == 'POST':
        form = RegistroSalidaForm(request.POST, request.FILES)
        if form.is_valid():
            registro = form.save(commit=False)
            registro.tipo_registro = 'SALIDA'
            now_local = timezone.localtime(timezone.now())
            registro.fecha_registro = now_local.date()
            registro.hora_registro = now_local.time()
            registro.vehiculo = solicitud.vehiculo_solicita
            registro.usuario = solicitud.usuario_solicita
            
            # Simulated Image Logic
            if not registro.imagen_panel:
                dummy_content = b'Simulated Image Content'
                registro.imagen_panel.save('simulated_dashboard_exit.txt', ContentFile(dummy_content), save=False)

            registro.save()
            
            # Update Vehicle Status to EN_USO
            vehiculo = solicitud.vehiculo_solicita
            vehiculo.estado = 'EN_USO'
            vehiculo.fecha_cambio_estado = now_local
            vehiculo.save()
            
            # Update Solicitud Status to EN_CURSO
            solicitud.estado = 'EN_CURSO'
            solicitud.validado_salida = True
            solicitud.fecha_salida_guardia = now_local
            # Save exit mileage to Solicitud
            if registro.kilometraje:
                 solicitud.kilometraje_salida = registro.kilometraje
            solicitud.save()
            
            return redirect('garaje:homeGuardia')
    else:
        form = RegistroSalidaForm()
        
    return render(request, 'registrarSalida.html', {'solicitud': solicitud, 'form': form})

def terminar_viaje(request, id):
    if not request.session.get('usuario_id'):
        return redirect('garaje:inicio')
    solicitud = get_object_or_404(Solicitud, id=id)
    print(f"DEBUG: Terminando viaje {id}")
    if request.method == 'POST':
        # Change status to POR_VALIDAR_LLEGADA so Guard sees it
        solicitud.estado = 'POR_VALIDAR_LLEGADA'
        solicitud.save()
        print(f"DEBUG: Viaje {id} marcado como POR_VALIDAR_LLEGADA")
        return redirect('garaje:homeFuncionario')
    return redirect('garaje:homeFuncionario')

def validar_llegada(request, id):
    if not request.session.get('usuario_id'):
        return redirect('garaje:inicio')
    solicitud = get_object_or_404(Solicitud, id=id)
    print(f"DEBUG: Validando llegada viaje {id}")
    
    if request.method == 'POST':
        try:
            # Retrieve form data from request
            kilometraje_llegada = request.POST.get('kilometraje_llegada')
            imagen = request.FILES.get('imagen_panel')
            
            if kilometraje_llegada:
                # Explicitly convert to int to avoid errors
                km = int(kilometraje_llegada)

                # Create Registro de Entrada
                now_local = timezone.localtime(timezone.now())
                registro = Registro(
                    tipo_registro='ENTRADA',
                    fecha_registro=now_local.date(),
                    hora_registro=now_local.time(),
                    kilometraje=km,
                    vehiculo=solicitud.vehiculo_solicita,
                    usuario=solicitud.usuario_solicita
                )
                
                # Image Logic (similar to Start Trip)
                if imagen:
                    registro.imagen_panel = imagen
                else:
                    # Create a dummy image file if none provided (simulated flow)
                    dummy_content = b'Simulated Image Content'
                    registro.imagen_panel.save('simulated_dashboard_entry.txt', ContentFile(dummy_content), save=False)

                registro.save()
                
                # Update Solicitud Status
                solicitud.estado = 'FINALIZADO'
                solicitud.kilometraje_llegada = km # Save arrival mileage
                solicitud.save()
                
                # Update Vehicle Status
                vehiculo = solicitud.vehiculo_solicita
                vehiculo.estado = 'DISPONIBLE'
                vehiculo.save()
                print(f"DEBUG: Llegada validada correctamente para viaje {id}")
                return redirect('garaje:homeGuardia')

        except Exception as e:
            print(f"ERROR en validar_llegada: {e}")
            
    # GET request: Render the validation page
    return render(request, 'validarLlegada.html', {'solicitud': solicitud})

def detalle_solicitud(request, id):
    solicitud = get_object_or_404(Solicitud, id=id)
    return render(request, 'detalleSolicitud.html', {'solicitud': solicitud})

def registrar_salida_manual(request):
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return redirect('garaje:inicio')
    
    # Simple check for Guardia role (or could use decorator)
    usuario_guardia = get_object_or_404(Usuario_ClaveUnica, id=usuario_id)
    if usuario_guardia.rol != 'Guardia':
        return redirect('garaje:inicio')

    if request.method == 'POST':
        vehiculo_id = request.POST.get('vehiculo_id')
        conductor_id = request.POST.get('conductor_id')
        kilometraje = request.POST.get('kilometraje')
        destino = request.POST.get('destino', 'Salida Manual Áreas')
        
        vehiculo = get_object_or_404(Vehiculo, id=vehiculo_id)
        conductor = get_object_or_404(Usuario_ClaveUnica, id=conductor_id)
        
        # 1. Create Solicitud (Auto-approved/In Progress)
        solicitud = Solicitud.objects.create(
            usuario_solicita=conductor,
            vehiculo_solicita=vehiculo,
            fecha=timezone.now().date(),
            hora_salida=timezone.now().time(),
            # dummy arrival time, will be updated on return
            hora_llegada=(timezone.now() + timedelta(hours=1)).time(), 
            destino=destino,
            tarea='Salida Manual (Guardia)',
            estado='EN_CURSO',
            validado_salida=True,
            fecha_salida_guardia=timezone.now(),
            kilometraje_salida=kilometraje # Save exit mileage
        )
        
        # 2. Create Registro Salida
        Registro.objects.create(
            fecha_registro=timezone.now().date(),
            hora_registro=timezone.now().time(),
            tipo_registro='SALIDA',
            kilometraje=kilometraje,
            vehiculo=vehiculo,
            usuario=usuario_guardia # Guardia creates the record
        )
        
        # 3. Update Vehicle Status
        vehiculo.estado = 'EN_USO'
        vehiculo.save()
        
        # 4. Assign Vehicle
        from .models import Vehiculo_Asignado
        Vehiculo_Asignado.objects.create(
            vehiculo=vehiculo,
            usuario=conductor,
            designado=True
        )
        
        return redirect('garaje:homeGuardia')

    # GET: Show form
    vehiculos_disponibles = Vehiculo.objects.filter(estado='DISPONIBLE')
    usuarios = Usuario_ClaveUnica.objects.all().order_by('nombre') # Or filter by drivers/funcionarios
    
    return render(request, 'registrarSalidaManual.html', {
        'vehiculos_disponibles': vehiculos_disponibles,
        'usuarios': usuarios
    })
