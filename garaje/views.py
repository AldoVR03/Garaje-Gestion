from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.core.mail import send_mail
from django.core.cache import cache
from django.urls import reverse
import os
from .models import Usuario_ClaveUnica, Vehiculo, Documento, Solicitud, Registro, ChecklistSolicitud, AlertaMantencion
from .forms import UsuarioForm, VehiculoForm, DocumentoForm
import resend
import logging
logger = logging.getLogger(__name__)
resend.api_key = os.environ.get('RESEND_API_KEY')

# ─── Generador de Token de Recuperación ─────────────────────────────────────
class TokenGeneratorRestablecimientoClave(PasswordResetTokenGenerator):
    def _make_hash_value(self, user, timestamp):
        # Asegura que si cambia la clave, el token anterior se invalida
        return str(user.pk) + str(user.clave_hash) + str(timestamp)

custom_token_generator = TokenGeneratorRestablecimientoClave()

# ─── Constantes de rate limiting ────────────────────────────────────────────
_LOGIN_MAX_INTENTOS = 5          # Máximo de intentos fallidos permitidos
_LOGIN_BLOQUEO_SEG  = 600        # Tiempo de bloqueo: 10 minutos

def _get_ip(request):
    """Extrae la IP real del cliente, considerando proxies (Vercel)."""
    x_forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded:
        return x_forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '0.0.0.0')


def inicioSesion(request):
    mensaje = None

    if request.method == 'POST':
        ip = _get_ip(request)
        cache_key_bloqueo   = f'login_bloqueado_{ip}'
        cache_key_intentos  = f'login_intentos_{ip}'

        # ── 1. Verificar si la IP está bloqueada ────────────────────────────
        if cache.get(cache_key_bloqueo):
            mensaje = 'Has superado el número de intentos. Intenta de nuevo en 10 minutos.'
            return render(request, 'inicioSesion.html', {'mensaje': mensaje})

        rut_ingresado  = request.POST.get('rut', '').strip()
        clave_ingresada = request.POST.get('clave', '')

        # ── 2. Normalizar RUT (sin puntos, con guión, lowercase) ────────────
        rut_limpio = rut_ingresado.replace('.', '').replace(' ', '').lower()
        rut_formateado = ''
        if '-' in rut_limpio:
            try:
                parte_num, dv = rut_limpio.split('-', 1)
                parte_num_con_puntos = "{:,}".format(int(parte_num)).replace(',', '.')
                rut_formateado = f"{parte_num_con_puntos}-{dv}"
            except (ValueError, IndexError):
                pass

        lista_formatos = list(set(f for f in [
            rut_ingresado,
            rut_limpio,
            rut_formateado,
        ] if f))

        # ── 3. Buscar usuario en BD ─────────────────────────────────────────
        usuario = Usuario_ClaveUnica.objects.filter(rut__in=lista_formatos).first()

        # ── 4. Validar clave con hash ──────────────────────────────────────
        autenticado = False
        if usuario and usuario.clave_hash:
            autenticado = check_password(clave_ingresada, usuario.clave_hash)

        if autenticado:
            # ── Éxito: limpiar contadores de intentos ──────────────────────
            cache.delete(cache_key_intentos)
            cache.delete(cache_key_bloqueo)

            request.session['usuario_id'] = usuario.id
            request.session.cycle_key()   # Previene session fixation

            rol = usuario.rol
            if rol == 'Admin':
                return redirect('garaje:homeAdmin')
            elif rol == 'Guardia':
                return redirect('garaje:homeGuardia')
            elif rol in ['Funcionario', 'Usuario']:
                return redirect('garaje:homeFuncionario')
            elif rol == 'Funcionario-representante':
                return redirect('garaje:homeRepresentante')
            elif rol == 'Mantenedor':
                return redirect('garaje:homeMantenedor')
            elif rol == 'Admin relleno':
                return redirect('garaje:homeAdminRelleno')
            else:
                mensaje = 'Acceso denegado para este rol.'
        else:
            # ── Fallo: incrementar contador y bloquear si es necesario ─────
            intentos = cache.get(cache_key_intentos, 0) + 1
            if intentos >= _LOGIN_MAX_INTENTOS:
                cache.set(cache_key_bloqueo, True, _LOGIN_BLOQUEO_SEG)
                cache.delete(cache_key_intentos)
                mensaje = 'Has superado el número de intentos. Intenta de nuevo en 10 minutos.'
            else:
                cache.set(cache_key_intentos, intentos, _LOGIN_BLOQUEO_SEG)
                restantes = _LOGIN_MAX_INTENTOS - intentos
                mensaje = f'RUT o contraseña incorrectos. Te quedan {restantes} intento(s) antes del bloqueo temporal.'

    return render(request, 'inicioSesion.html', {'mensaje': mensaje})

def recuperar_clave(request):
    if request.method == 'POST':
        correo = request.POST.get('correo', '').strip()
        if correo:
            usuario = Usuario_ClaveUnica.objects.filter(correo=correo).first()
            if usuario:
                # 1. Generar token único y seguro
                token = custom_token_generator.make_token(usuario)
                uid = urlsafe_base64_encode(force_bytes(usuario.pk))

                # 2. Construir la URL absoluta
                reset_url = request.build_absolute_uri(
                    reverse('garaje:reset_clave_confirmacion', kwargs={'uidb64': uid, 'token': token})
                )

                # 3. Enviar el correo electrónico
                asunto = "Recuperación de Contraseña - Garaje Municipal"
                mensaje_correo = f"Hola {usuario.nombre},\n\nPara restablecer tu contraseña, haz clic en el siguiente enlace:\n\n{reset_url}\n\nSi no solicitaste esto, ignora este correo."
                try:
                    result = resend.Emails.send({
                        "from": "onboarding@resend.dev",
                        "to": usuario.correo,
                        "subject": asunto,
                        "text": mensaje_correo
                    })
                    logger.error(f"Resend resultado: {result}")
                except Exception as e:
                    logger.error(f"Resend error: {e}")

            # Mostramos éxito incluso si el correo no existe para evitar enumeración de usuarios
            return render(request, 'inicioSesion.html', {
                'mensaje': f'Si el correo {correo} está registrado en nuestro sistema, en breve recibirás instrucciones para recuperar tu contraseña.',
                'tipo_mensaje': 'success'
            })
    return redirect('garaje:inicio')

def reset_clave_confirmacion(request, uidb64, token):
    try:
        # Decodificar el ID de usuario
        uid = force_str(urlsafe_base64_decode(uidb64))
        usuario = Usuario_ClaveUnica.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, Usuario_ClaveUnica.DoesNotExist):
        usuario = None

    # Validar el token y el usuario
    if usuario is not None and custom_token_generator.check_token(usuario, token):
        error_clave = None
        if request.method == 'POST':
            # Guardamos la nueva contraseña
            clave_nueva = request.POST.get('clave_nueva', '').strip()
            clave_confirmacion = request.POST.get('clave_confirmacion', '').strip()

            if not clave_nueva:
                error_clave = "Debes proveer una contraseña válida."
            elif clave_nueva != clave_confirmacion:
                error_clave = "Las contraseñas no coinciden."
            else:
                usuario.clave_hash = make_password(clave_nueva)
                usuario.save()
                return render(request, 'inicioSesion.html', {
                    'mensaje': 'Tu contraseña ha sido restablecida exitosamente. Ahora puedes iniciar sesión.',
                    'tipo_mensaje': 'success'
                })

        # Mostrar el panel para el ingreso de la nueva clave
        return render(request, 'resetearClave.html', {
            'error_clave': error_clave,
            'uidb64': uidb64,
            'token': token
        })
    else:
        # El enlace caducó o ya fue usado
        return render(request, 'inicioSesion.html', {
            'mensaje': 'El enlace para restablecer la contraseña es inválido o ha expirado. Por favor solicita uno nuevo.'
        })

def homeFuncionario(request):
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return redirect('garaje:inicio')
    
    usuario = get_object_or_404(Usuario_ClaveUnica, id=usuario_id)

    if usuario.rol not in ['Funcionario', 'Usuario']:
         return redirect('garaje:inicio')

    solicitudes = Solicitud.objects.filter(usuario_solicita=usuario).order_by('-fecha', '-id')
    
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

    solicitudes = Solicitud.objects.filter(usuario_solicita=usuario).order_by('-fecha', '-id')
    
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
            motivo = request.POST.get('motivo_rechazo')
            if motivo:
                solicitud.motivo_rechazo = motivo.strip()
        solicitud.save()
        
        return redirect('garaje:gestionar_solicitudes_area')

    # Filter requests: PENDING and Matching Area
    if usuario.area:
        solicitudes = Solicitud.objects.filter(
            estado='PENDIENTE',
            vehiculo_solicita__departamento=usuario.area
        ).order_by('-fecha', '-id')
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
    
    # Get all vehicles, excluding those with missing documentation or in maintenance
    vehiculos = Vehiculo.objects.exclude(estado__in=['FALTA_DOCUMENTACION', 'EN_MANTENCION'])
    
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
    
    # Get all vehicles, excluding those with missing documentation or in maintenance
    vehiculos = Vehiculo.objects.exclude(estado__in=['FALTA_DOCUMENTACION', 'EN_MANTENCION'])
    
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


def homeAdminRelleno(request):
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return redirect('garaje:inicio')

    usuario = get_object_or_404(Usuario_ClaveUnica, id=usuario_id)

    if usuario.rol != 'Admin relleno':
        return redirect('garaje:inicio')

    from .models import Empresa, VehiculoRelleno, Producto, RegistroRelleno
    return render(request, 'homeAdminRelleno.html', {
        'usuario': usuario,
        'total_empresas': Empresa.objects.count(),
        'total_vehiculos_relleno': VehiculoRelleno.objects.count(),
        'total_productos': Producto.objects.count(),
        'total_registros': RegistroRelleno.objects.count(),
    })


# ─── Vistas CRUD del módulo Relleno ──────────────────────────────────────────

def _check_relleno(request, allow_admin=False):
    """Helper: verifica sesión y rol Admin relleno. Devuelve (usuario, redirect_response)."""
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return None, redirect('garaje:inicio')
    usuario = get_object_or_404(Usuario_ClaveUnica, id=usuario_id)
    
    roles_permitidos = ['Admin relleno']
    if allow_admin:
        roles_permitidos.append('Admin')
        
    if usuario.rol not in roles_permitidos:
        return None, redirect('garaje:inicio')
    return usuario, None


def admin_relleno_empresas(request):
    from .models import Empresa
    from .forms import EmpresaForm
    usuario, redir = _check_relleno(request)
    if redir:
        return redir

    form = EmpresaForm()
    if request.method == 'POST':
        form = EmpresaForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('garaje:admin_relleno_empresas')

    empresas = Empresa.objects.all().order_by('nombre_razon')
    return render(request, 'empresasRelleno.html', {
        'usuario': usuario,
        'empresas': empresas,
        'form': form,
    })


def admin_relleno_transportistas(request):
    from .models import TransportistaRelleno, Empresa
    from .forms import TransportistaRellenoForm
    usuario, redir = _check_relleno(request)
    if redir:
        return redir

    form = TransportistaRellenoForm()
    if request.method == 'POST':
        form = TransportistaRellenoForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('garaje:admin_relleno_transportistas')

    transportistas = TransportistaRelleno.objects.all().select_related('empresa').order_by('nombre')
    empresas = Empresa.objects.all().order_by('nombre_razon')
    return render(request, 'transportistaRelleno.html', {
        'usuario': usuario,
        'transportistas': transportistas,
        'empresas': empresas,
        'form': form,
    })


def admin_relleno_transportista_eliminar(request, id):
    from .models import TransportistaRelleno
    usuario, redir = _check_relleno(request)
    if redir:
        return redir
    try:
        t = TransportistaRelleno.objects.get(pk=id)
        t.delete()
    except TransportistaRelleno.DoesNotExist:
        pass
    return redirect('garaje:admin_relleno_transportistas')


def admin_relleno_vehiculos(request):
    from .models import VehiculoRelleno
    from .forms import VehiculoRellenoForm
    usuario, redir = _check_relleno(request)
    if redir:
        return redir

    form = VehiculoRellenoForm()
    if request.method == 'POST':
        form = VehiculoRellenoForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('garaje:admin_relleno_vehiculos')

    vehiculos = VehiculoRelleno.objects.all().order_by('patente')
    return render(request, 'vehiculosRelleno.html', {
        'usuario': usuario,
        'vehiculos': vehiculos,
        'form': form,
    })


def admin_relleno_productos(request):
    from .models import Producto
    from .forms import ProductoForm
    usuario, redir = _check_relleno(request)
    if redir:
        return redir

    form = ProductoForm()
    if request.method == 'POST':
        form = ProductoForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('garaje:admin_relleno_productos')

    productos = Producto.objects.all().order_by('tipo')
    return render(request, 'productosRelleno.html', {
        'usuario': usuario,
        'productos': productos,
        'form': form,
    })


def admin_relleno_empresa_eliminar(request, id):
    from .models import Empresa
    usuario, redir = _check_relleno(request)
    if redir:
        return redir
    try:
        Empresa.objects.get(pk=id).delete()
    except Empresa.DoesNotExist:
        pass
    return redirect('garaje:admin_relleno_empresas')


def admin_relleno_vehiculo_eliminar(request, id):
    from .models import VehiculoRelleno
    usuario, redir = _check_relleno(request)
    if redir:
        return redir
    try:
        VehiculoRelleno.objects.get(pk=id).delete()
    except VehiculoRelleno.DoesNotExist:
        pass
    return redirect('garaje:admin_relleno_vehiculos')


def admin_relleno_producto_eliminar(request, id):
    from .models import Producto
    usuario, redir = _check_relleno(request)
    if redir:
        return redir
    try:
        Producto.objects.get(pk=id).delete()
    except Producto.DoesNotExist:
        pass
    return redirect('garaje:admin_relleno_productos')


def _vehiculos_en_patio():
    """
    Retorna una lista de dicts con info de cada VehiculoRelleno (o vehículo particular) cuyo último
    movimiento registrado es ENTRADA (es decir, están actualmente en patio).
    """
    from .models import RegistroRelleno, VehiculoRelleno
    en_patio = []
    
    # 1. Vehículos de Empresa
    for v in VehiculoRelleno.objects.filter(estado='ACTIVO'):
        ultimo = (
            RegistroRelleno.objects
            .filter(vehiculo=v, es_particular=False)
            .order_by('-fecha_hora', '-id')
            .first()
        )
        if ultimo and ultimo.tipo_movimiento == 'ENTRADA':
            en_patio.append({
                'vehiculo': v,
                'es_particular': False,
                'ultimo_registro': ultimo,
                'identificador_unico': f"empresa_{v.id}",
                'patente': v.patente,
                'tipo_camion': v.tipo_camion,
                'empresa_nombre': ultimo.empresa.nombre_razon if ultimo.empresa else 'Desconocida',
                'vehiculo_id_raw': v.id
            })

    # 2. Vehículos Particulares (buscamos por patente_particular únicas)
    patentes_particulares = RegistroRelleno.objects.filter(es_particular=True).values_list('patente_particular', flat=True).distinct()
    for patente in patentes_particulares:
        if patente:
            ultimo = (
                RegistroRelleno.objects
                .filter(patente_particular=patente, es_particular=True)
                .order_by('-fecha_hora', '-id')
                .first()
            )
            if ultimo and ultimo.tipo_movimiento == 'ENTRADA':
                en_patio.append({
                    'vehiculo': None,
                    'es_particular': True,
                    'ultimo_registro': ultimo,
                    'identificador_unico': f"particular_{patente}",
                    'patente': patente,
                    'tipo_camion': 'Particular',
                    'empresa_nombre': 'PARTICULAR',
                    'vehiculo_id_raw': patente # Usamos la patente como "ID" en JS
                })

    return en_patio


def admin_relleno_registros(request):
    from .models import RegistroRelleno, Empresa, Producto
    from .forms import RegistroRellenoForm
    from django.utils import timezone as tz
    usuario, redir = _check_relleno(request, allow_admin=True)
    if redir:
        return redir

    error_msg = None
    form = RegistroRellenoForm()

    if request.method == 'POST':
        accion = request.POST.get('accion', 'registro')

        if accion == 'salida_rapida':
            # Salida rápida desde el modal: construimos el registro directamente
            from .models import VehiculoRelleno, BoletaRelleno
            from decimal import Decimal
            
            tipo_salida = request.POST.get('tipo_salida', 'empresa') # 'empresa' o 'particular'
            vehiculo_identificador = request.POST.get('vehiculo_id') # ID si es empresa, Patente si es particular
            conductor_nombre = request.POST.get('conductor')
            pesaje_raw  = request.POST.get('pesaje', '0').replace(',', '.')
            
            try:
                pesaje = Decimal(pesaje_raw)
                vehiculos_patio = _vehiculos_en_patio()
                
                if tipo_salida == 'empresa':
                    vehiculo = VehiculoRelleno.objects.get(id=vehiculo_identificador)
                    dict_vehiculo_patio = next((item for item in vehiculos_patio if item['vehiculo'] and item['vehiculo'].id == vehiculo.id), None)
                    
                    if not dict_vehiculo_patio:
                        error_msg = f"El vehículo {vehiculo.patente} no tiene una entrada activa."
                    else:
                        ultimo_registro = dict_vehiculo_patio['ultimo_registro']
                        
                        registro_salida = RegistroRelleno.objects.create(
                            es_particular=False,
                            vehiculo=vehiculo,
                            empresa=ultimo_registro.empresa,
                            transportista=ultimo_registro.transportista,
                            producto=ultimo_registro.producto,
                            pesaje=pesaje,
                            tipo_movimiento='SALIDA',
                            fecha_hora=tz.now(),
                        )
                        
                        if conductor_nombre:
                            peso_neto = ultimo_registro.pesaje - pesaje
                            BoletaRelleno.objects.create(
                                registro_salida=registro_salida,
                                conductor=conductor_nombre,
                                peso_entrada=ultimo_registro.pesaje,
                                peso_salida=pesaje,
                                peso_neto=peso_neto
                            )
                        return redirect('garaje:admin_relleno_registros')
                        
                elif tipo_salida == 'particular':
                    patente_part = vehiculo_identificador
                    dict_vehiculo_patio = next((item for item in vehiculos_patio if item['es_particular'] and item['patente'] == patente_part), None)
                    
                    if not dict_vehiculo_patio:
                        error_msg = f"El vehículo particular {patente_part} no tiene una entrada activa."
                    else:
                        ultimo_registro = dict_vehiculo_patio['ultimo_registro']
                        
                        registro_salida = RegistroRelleno.objects.create(
                            es_particular=True,
                            patente_particular=patente_part,
                            conductor_particular=ultimo_registro.conductor_particular, # Mantenemos el conductor
                            producto=ultimo_registro.producto,
                            pesaje=pesaje,
                            tipo_movimiento='SALIDA',
                            fecha_hora=tz.now(),
                        )
                        
                        if conductor_nombre:
                            peso_neto = ultimo_registro.pesaje - pesaje
                            BoletaRelleno.objects.create(
                                registro_salida=registro_salida,
                                conductor=conductor_nombre,
                                peso_entrada=ultimo_registro.pesaje,
                                peso_salida=pesaje,
                                peso_neto=peso_neto
                            )
                        return redirect('garaje:admin_relleno_registros')

            except Exception as exc:
                error_msg = f"Error al registrar salida: {exc}"

        else:
            # Registro normal desde el formulario grande
            form = RegistroRellenoForm(request.POST)
            if form.is_valid():
                obj = form.save(commit=False)
                vehiculos_patio = _vehiculos_en_patio()
                
                # Obtener qué identificadores están en el patio
                ids_patio_empresa = {d['vehiculo'].id for d in vehiculos_patio if not d['es_particular']}
                patentes_patio_particular = {d['patente'] for d in vehiculos_patio if d['es_particular']}

                if obj.tipo_movimiento == 'ENTRADA':
                    if not obj.es_particular and obj.vehiculo.id in ids_patio_empresa:
                        form.add_error('vehiculo', f"'{obj.vehiculo.patente}' ya tiene una ENTRADA activa. Primero registre su salida.")
                    elif obj.es_particular and obj.patente_particular in patentes_patio_particular:
                        form.add_error('patente_particular', f"'{obj.patente_particular}' ya tiene una ENTRADA activa. Primero registre su salida.")
                    else:
                        obj.save()
                        return redirect('garaje:admin_relleno_registros')
                elif obj.tipo_movimiento == 'SALIDA':
                    if not obj.es_particular and obj.vehiculo.id not in ids_patio_empresa:
                        form.add_error('vehiculo', f"'{obj.vehiculo.patente}' no está en patio. No se puede registrar salida.")
                    elif obj.es_particular and obj.patente_particular not in patentes_patio_particular:
                        form.add_error('patente_particular', f"'{obj.patente_particular}' no está en patio. No se puede registrar salida.")
                    else:
                        obj.save()
                        return redirect('garaje:admin_relleno_registros')

    # Filters
    fecha_inicio = request.GET.get('fecha_inicio')
    fecha_fin = request.GET.get('fecha_fin')
    busq_empresa = request.GET.get('busq_empresa', '').strip()
    
    registros = RegistroRelleno.objects.all().select_related('vehiculo', 'empresa', 'producto').order_by('-id')
    
    if fecha_inicio:
        registros = registros.filter(fecha_hora__gte=fecha_inicio)
    if fecha_fin:
        # Include the entire end date by adding 1 day if we only have the date part
        registros = registros.filter(fecha_hora__lte=f"{fecha_fin} 23:59:59")
    if busq_empresa:
        try:
            registros = registros.filter(empresa_id=int(busq_empresa))
        except ValueError:
            pass
            
    registros = registros[:100]

    vehiculos_en_patio = _vehiculos_en_patio()
    
    from .models import Empresa, Producto, TransportistaRelleno
    empresas_lista  = Empresa.objects.all().order_by('nombre_razon')
    productos_lista = Producto.objects.all().order_by('tipo')
    
    # Need to send transportistas to template to do JS filtering
    transportistas = TransportistaRelleno.objects.all().select_related('empresa')
    
    # We pass it as a simple list of dicts that we can json_script in the template
    transportistas_list = [
        {'id': t.id, 'nombre': t.nombre, 'empresa_id': t.empresa.id} for t in transportistas
    ]

    # Obtener la lista de empresas que tienen al menos 1 registro
    empresas_filtro_ids = RegistroRelleno.objects.values_list('empresa_id', flat=True).distinct()
    empresas_filtro = Empresa.objects.filter(id__in=empresas_filtro_ids).order_by('nombre_razon')

    # Para evitar errores del autoformateador HTML con '==', calculamos 'is_selected' en back-end
    busq_id = int(busq_empresa) if busq_empresa.isdigit() else None
    for emp in empresas_filtro:
        emp.is_selected = (emp.id == busq_id)
    
    return render(request, 'registrosRelleno.html', {
        'usuario': usuario,
        'registros': registros,
        'form': form,
        'error_msg': error_msg,
        'vehiculos_en_patio': vehiculos_en_patio,
        'empresas_lista': empresas_lista,
        'productos_lista': productos_lista,
        'transportistas_lista': transportistas_list,
        'fecha_inicio': fecha_inicio,
        'fecha_fin': fecha_fin,
        'busq_empresa': busq_empresa,
        'empresas_filtro': empresas_filtro,
    })


def admin_relleno_registros_pdf(request):
    from .models import RegistroRelleno
    from fpdf import FPDF
    from django.utils import timezone
    
    usuario, redir = _check_relleno(request, allow_admin=True)
    if redir:
        return redir

    fecha_inicio = request.GET.get('fecha_inicio')
    fecha_fin = request.GET.get('fecha_fin')
    
    registros = RegistroRelleno.objects.all().select_related('vehiculo', 'empresa', 'producto').order_by('-id')
    
    if fecha_inicio:
        registros = registros.filter(fecha_hora__gte=fecha_inicio)
    if fecha_fin:
        registros = registros.filter(fecha_hora__lte=f"{fecha_fin} 23:59:59")
        
    class PDF(FPDF):
        def header(self):
            self.set_font('helvetica', 'B', 15)
            self.cell(0, 10, 'Reporte de Registros de Relleno', border=False, new_x="LMARGIN", new_y="NEXT", align='C')
            self.ln(5)

        def footer(self):
            self.set_y(-15)
            self.set_font('helvetica', 'I', 8)
            self.cell(0, 10, f'Página {self.page_no()}/{{nb}}', align='C')

    pdf = PDF(orientation="L") # Landscape for better table fit
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_font('helvetica', '', 12)

    # Filtros Aplicados
    pdf.set_font('helvetica', 'B', 12)
    pdf.cell(0, 10, 'Filtros Aplicados:', new_x="LMARGIN", new_y="NEXT")
    pdf.set_font('helvetica', '', 10)
    if fecha_inicio or fecha_fin:
        if fecha_inicio:
            pdf.cell(0, 6, f"Desde: {fecha_inicio}", new_x="LMARGIN", new_y="NEXT")
        if fecha_fin:
            pdf.cell(0, 6, f"Hasta: {fecha_fin}", new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.cell(0, 6, "Ninguno (Mostrando todos los registros recientes)", new_x="LMARGIN", new_y="NEXT")
    
    pdf.cell(0, 6, f"Total de Registros: {registros.count()}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    # Table Header
    pdf.set_font('helvetica', 'B', 10)
    pdf.set_fill_color(200, 220, 255)
    pdf.cell(35, 7, 'Fecha y Hora', border=1, fill=True)
    pdf.cell(20, 7, 'Tipo', border=1, fill=True)
    pdf.cell(25, 7, 'Vehículo', border=1, fill=True)
    pdf.cell(60, 7, 'Empresa', border=1, fill=True)
    pdf.cell(60, 7, 'Conductor', border=1, fill=True)
    pdf.cell(50, 7, 'Producto', border=1, fill=True)
    pdf.cell(25, 7, 'Pesaje (T)', border=1, fill=True, new_x="LMARGIN", new_y="NEXT")
    
    # Table Body
    pdf.set_font('helvetica', '', 9)

    for r in registros:
        fecha_local = timezone.localtime(r.fecha_hora)
        fecha_str = fecha_local.strftime("%d/%m/%Y %H:%M")
        
        pdf.cell(35, 7, fecha_str, border=1)
        pdf.cell(20, 7, str(r.tipo_movimiento), border=1)
        
        patente = r.patente_mostrar()
        pdf.cell(25, 7, str(patente), border=1)
        
        empresa = r.empresa_mostrar()
        pdf.cell(60, 7, str(empresa)[:35], border=1) # Truncate long names
        
        conductor = r.conductor_mostrar()
        pdf.cell(60, 7, str(conductor)[:35], border=1)
        
        producto_str = str(r.producto.tipo) if r.producto else "-"
        pdf.cell(50, 7, producto_str[:30], border=1)
        pdf.cell(25, 7, f"{r.pesaje:.0f}", border=1, new_x="LMARGIN", new_y="NEXT")

    from django.http import HttpResponse    
    response = HttpResponse(bytes(pdf.output()), content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="reporte_registros_relleno.pdf"'
    
    return response

def admin_relleno_boletas(request):
    from .models import BoletaRelleno
    usuario, redir = _check_relleno(request, allow_admin=True)
    if redir:
        return redir

    from .models import BoletaRelleno, Empresa
    
    fecha_inicio = request.GET.get('fecha_inicio')
    fecha_fin = request.GET.get('fecha_fin')
    busq_empresa = request.GET.get('busq_empresa', '').strip()
    busq_conductor = request.GET.get('busq_conductor', '').strip()

    boletas = BoletaRelleno.objects.all().select_related('registro_salida__vehiculo', 'registro_salida__empresa', 'registro_salida__producto').order_by('-fecha_generacion')

    if fecha_inicio:
        boletas = boletas.filter(fecha_generacion__gte=fecha_inicio)
    if fecha_fin:
        boletas = boletas.filter(fecha_generacion__lte=f"{fecha_fin} 23:59:59")
    if busq_empresa:
        # Ahora busq_empresa es el ID de la empresa desde el <select>
        try:
            boletas = boletas.filter(registro_salida__empresa_id=int(busq_empresa))
        except ValueError:
            pass
    if busq_conductor:
        boletas = boletas.filter(conductor__icontains=busq_conductor)

    boletas = boletas[:100]

    # Obtener la lista de empresas que tienen al menos 1 boleta registrada
    empresas_ids = BoletaRelleno.objects.values_list('registro_salida__empresa_id', flat=True).distinct()
    empresas_list = Empresa.objects.filter(id__in=empresas_ids).order_by('nombre_razon')

    # Para evitar errores del autoformateador HTML con '==', calculamos 'is_selected' en back-end
    busq_id = int(busq_empresa) if busq_empresa.isdigit() else None
    for emp in empresas_list:
        emp.is_selected = (emp.id == busq_id)

    return render(request, 'boletasRelleno.html', {
        'usuario': usuario,
        'boletas': boletas,
        'fecha_inicio': fecha_inicio,
        'fecha_fin': fecha_fin,
        'busq_empresa': busq_empresa,
        'busq_conductor': busq_conductor,
        'empresas_list': empresas_list,
    })

def boleta_relleno_pdf(request, id):
    from .models import BoletaRelleno
    from fpdf import FPDF
    from django.utils import timezone
    from django.http import HttpResponse
    import os
    from django.conf import settings

    usuario, redir = _check_relleno(request, allow_admin=True)
    if redir:
        return redir

    boleta = get_object_or_404(BoletaRelleno, id=id)

    # Ruta absoluta al logo usando BASE_DIR de Django
    LOGO_PATH = os.path.join(str(settings.BASE_DIR), 'img', 'Logo-Tocopilla-Color.png')
    print(f"DEBUG LOGO_PATH: {LOGO_PATH}")
    print(f"DEBUG LOGO EXISTS: {os.path.exists(LOGO_PATH)}")

    class PDF(FPDF):
        def header(self):
            pass

        def footer(self):
            pass

        def print_ticket(self, title):
            top_y = self.get_y()

            # Logo en esquina superior izquierda (imagen con color)
            if os.path.exists(LOGO_PATH):
                self.image(LOGO_PATH, x=10, y=top_y, w=47)

            # Título centrado
            self.set_y(top_y)
            self.set_font('helvetica', 'B', 14)
            self.cell(0, 8, 'BOLETA DE RELLENO', border=False, new_x="LMARGIN", new_y="NEXT", align='C')
            self.set_font('helvetica', 'B', 11)
            self.cell(0, 6, title, border=False, new_x="LMARGIN", new_y="NEXT", align='C')
            self.ln(4)

            # Formateo de fecha
            fecha_local = timezone.localtime(boleta.fecha_generacion)
            fecha_str = fecha_local.strftime("%d/%m/%Y")
            hora_str = fecha_local.strftime("%H:%M")
            producto_str = str(boleta.registro_salida.producto.tipo) if boleta.registro_salida.producto else "Sin especificar"

            # Dimensiones de la tabla
            w_col1 = 45
            w_col2 = 100
            h_row = 7

            # Centrar la tabla (Página A4 width = 210, márgenes = 10 -> ancho útil = 190. Ancho tabla = 145)
            offset = (190 - (w_col1 + w_col2)) / 2


            self.set_font('helvetica', '', 10)
            # Formatear pesos omitiendo '.00'
            def format_peso(peso):
                peso_str = f"{peso:.2f}"
                if peso_str.endswith(".00"):
                    return f"{peso:.0f}"
                return peso_str.replace('.', ',')

            p_ent = format_peso(boleta.peso_entrada)
            p_sal = format_peso(boleta.peso_salida)
            p_net = format_peso(boleta.peso_neto)

            filas = [
                ('N° Boleta', str(boleta.id)),
                ('Fecha / Hora', f"{fecha_str} {hora_str}"),
                ('Patente', str(boleta.registro_salida.vehiculo.patente)),
                ('Empresa', str(boleta.registro_salida.empresa.nombre_razon)),
                ('Conductor', str(boleta.conductor)),
                ('Pesaje Entrada (T)', p_ent),
                ('Pesaje Salida (T)', p_sal),
                ('Peso Neto (T)', p_net),
            ]
            
            for index, (label, valor) in enumerate(filas):
                self.set_x(10 + offset)
                self.set_font('helvetica', 'B', 10)
                self.cell(w_col1, h_row, label, border=1)
                
                # Resaltar el peso neto
                if index == 7:
                    self.set_font('helvetica', 'B', 10)
                else:
                    self.set_font('helvetica', '', 10)
                    
                self.cell(w_col2, h_row, valor, border=1, new_x="LMARGIN", new_y="NEXT")

    pdf = PDF(orientation="P") # Portrait
    pdf.add_page()
    
    # Imprimir arriba
    pdf.print_ticket("COPIA PORTERÍA")
    
    # Línea de corte
    pdf.set_draw_color(180, 180, 180)
    pdf.set_line_width(0.5)
    pdf.line(10, 140, 200, 140)
    pdf.set_draw_color(0, 0, 0)
    pdf.set_line_width(0.2)
    
    pdf.set_y(148)
    
    # Imprimir abajo
    pdf.print_ticket("COPIA CONDUCTOR")

    response = HttpResponse(bytes(pdf.output()), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="boleta_relleno_{boleta.id}.pdf"'
    
    return response


def admin_solo_registros_relleno(request):
    from .models import BoletaRelleno
    usuario, redir = _check_relleno(request, allow_admin=True)
    if redir:
        return redir
        
    fecha_inicio = request.GET.get('fecha_inicio')
    fecha_fin = request.GET.get('fecha_fin')
    
    boletas = BoletaRelleno.objects.all().select_related('registro_salida__vehiculo', 'registro_salida__empresa', 'registro_salida__producto').order_by('-id')
    
    if fecha_inicio:
        boletas = boletas.filter(fecha_generacion__gte=fecha_inicio)
    if fecha_fin:
        boletas = boletas.filter(fecha_generacion__lte=f"{fecha_fin} 23:59:59")
        
    boletas = boletas[:100]
    
    return render(request, 'adminRegistrosRelleno.html', {
        'usuario': usuario,
        'boletas': boletas,
        'fecha_inicio': fecha_inicio,
        'fecha_fin': fecha_fin,
    })

def admin_solo_registros_relleno_pdf(request):
    from .models import BoletaRelleno
    from fpdf import FPDF
    from django.utils import timezone
    
    usuario, redir = _check_relleno(request, allow_admin=True)
    if redir:
        return redir

    fecha_inicio = request.GET.get('fecha_inicio')
    fecha_fin = request.GET.get('fecha_fin')
    
    boletas = BoletaRelleno.objects.all().select_related('registro_salida__vehiculo', 'registro_salida__empresa', 'registro_salida__producto').order_by('-id')
    
    if fecha_inicio:
        boletas = boletas.filter(fecha_generacion__gte=fecha_inicio)
    if fecha_fin:
        boletas = boletas.filter(fecha_generacion__lte=f"{fecha_fin} 23:59:59")
        
    class PDF(FPDF):
        def header(self):
            self.set_font('helvetica', 'B', 15)
            self.cell(0, 10, 'Reporte de Boletas de Relleno', border=False, new_x="LMARGIN", new_y="NEXT", align='C')
            self.ln(5)

        def footer(self):
            self.set_y(-15)
            self.set_font('helvetica', 'I', 8)
            self.cell(0, 10, f'Página {self.page_no()}/{{nb}}', align='C')

    pdf = PDF(orientation="L") # Landscape
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_font('helvetica', '', 12)

    # Filtros Aplicados
    pdf.set_font('helvetica', 'B', 12)
    pdf.cell(0, 10, 'Filtros Aplicados:', new_x="LMARGIN", new_y="NEXT")
    pdf.set_font('helvetica', '', 10)
    if fecha_inicio or fecha_fin:
        if fecha_inicio:
            pdf.cell(0, 6, f"Desde: {fecha_inicio}", new_x="LMARGIN", new_y="NEXT")
        if fecha_fin:
            pdf.cell(0, 6, f"Hasta: {fecha_fin}", new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.cell(0, 6, "Ninguno (Mostrando todas las boletas recientes)", new_x="LMARGIN", new_y="NEXT")
    
    pdf.cell(0, 6, f"Total de Boletas: {boletas.count()}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    # Table Header
    pdf.set_font('helvetica', 'B', 10)
    pdf.set_fill_color(200, 220, 255)
    pdf.cell(20, 7, 'Nº', border=1, fill=True)
    pdf.cell(35, 7, 'Fecha', border=1, fill=True)
    pdf.cell(25, 7, 'Patente', border=1, fill=True)
    pdf.cell(60, 7, 'Empresa', border=1, fill=True)
    pdf.cell(50, 7, 'Conductor', border=1, fill=True)
    pdf.cell(40, 7, 'Producto', border=1, fill=True)
    pdf.cell(25, 7, 'Neto (T)', border=1, fill=True, new_x="LMARGIN", new_y="NEXT")
    
    # Table Body
    pdf.set_font('helvetica', '', 10)

    # Formatear pesos omitiendo '.00'
    def format_peso(peso):
        peso_str = f"{peso:.2f}"
        if peso_str.endswith(".00"):
            return f"{peso:.0f}"
        return peso_str.replace('.', ',')

    for b in boletas:
        fecha_local = timezone.localtime(b.fecha_generacion)
        fecha_str = fecha_local.strftime("%d/%m/%Y %H:%M")
        
        pdf.cell(20, 7, f"#{b.id}", border=1)
        pdf.cell(35, 7, fecha_str, border=1)
        pdf.cell(25, 7, str(b.registro_salida.vehiculo.patente), border=1)
        pdf.cell(60, 7, str(b.registro_salida.empresa.nombre_razon)[:30], border=1)
        pdf.cell(50, 7, str(b.conductor)[:25], border=1)
        
        producto_str = str(b.registro_salida.producto.tipo) if b.registro_salida.producto else "-"
        pdf.cell(40, 7, producto_str[:20], border=1)
        pdf.cell(25, 7, format_peso(b.peso_neto), border=1, new_x="LMARGIN", new_y="NEXT")

    from django.http import HttpResponse    
    response = HttpResponse(bytes(pdf.output()), content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="reporte_boletas_relleno.pdf"'
    
    return response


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
    mantenciones = Mantencion.objects.all().order_by('id')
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
    usuario = Usuario_ClaveUnica.objects.all()  # Mostrar todos los roles, incluyendo "Admin"
    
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
    error_clave = None
    if request.method == 'POST':
        form = UsuarioForm(request.POST)
        clave_nueva = request.POST.get('clave_nueva', '').strip()
        clave_confirmacion = request.POST.get('clave_confirmacion', '').strip()

        if not clave_nueva:
            error_clave = 'Debes ingresar una contraseña para el nuevo usuario.'
        elif clave_nueva != clave_confirmacion:
            error_clave = 'Las contraseñas no coinciden.'
        elif form.is_valid() and not error_clave:
            usuario = form.save(commit=False)
            usuario.clave_hash = make_password(clave_nueva)
            usuario.save()
            return redirect('garaje:admin_usuario')
    else:
        form = UsuarioForm()

    return render(request, 'crearUsuario.html', {'form': form, 'error_clave': error_clave})


def editar_usuario(request, id):
    usuarios = get_object_or_404(Usuario_ClaveUnica, id=id)
    
    # Get all vehicles and currently assigned vehicles
    from .models import Vehiculo_Asignado
    vehiculos_disponibles = Vehiculo.objects.filter(estado='DISPONIBLE')  # Only available vehicles
    vehiculos_asignados = Vehiculo_Asignado.objects.filter(usuario=usuarios)
    vehiculos_asignados_ids = list(vehiculos_asignados.values_list('vehiculo_id', flat=True))
    error_clave = None
    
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
                usuario_obj = form.save(commit=False)
                # Si se ingresa una nueva clave, la hasheamos; si no, conservamos la actual
                clave_nueva = request.POST.get('clave_nueva', '').strip()
                if clave_nueva:
                    usuario_obj.clave_hash = make_password(clave_nueva)
                usuario_obj.save()
                return redirect('garaje:admin_usuario')
    else:
        form = UsuarioForm(instance=usuarios)
    
    return render(request, 'editarUsuario.html', {
        'form': form,
        'usuarios': usuarios,
        'vehiculos_disponibles': vehiculos_disponibles,
        'vehiculos_asignados_ids': vehiculos_asignados_ids,
        'vehiculos_asignados': vehiculos_asignados,
        'error_clave': error_clave,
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
            motivo = request.POST.get('motivo_rechazo')
            if motivo:
                solicitud.motivo_rechazo = motivo.strip()
        solicitud.save()
    return redirect('garaje:admin_solicitudes')

from django.db.models import Q


from django.http import HttpResponse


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

from fpdf import FPDF

def reporte_uso_pdf(request):
    context = _get_reporte_uso_context(request)
    
    # Extract data from context
    solicitudes = context.get('solicitudes')
    vehiculos_stats = context.get('vehiculos_stats')
    total_viajes = context.get('total_viajes')
    most_used = context.get('most_used')
    filtros = context.get('filtros', {})

    # Create PDF
    class PDF(FPDF):
        def header(self):
            # Logo (optional, if you have one static file path correct)
            # self.image('logo.png', 10, 8, 33)
            self.set_font('helvetica', 'B', 15)
            self.cell(0, 10, 'Reporte de Uso de Vehículos', border=False, new_x="LMARGIN", new_y="NEXT", align='C')
            self.ln(5)

        def footer(self):
            self.set_y(-15)
            self.set_font('helvetica', 'I', 8)
            self.cell(0, 10, f'Página {self.page_no()}/{{nb}}', align='C')

    pdf = PDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_font('helvetica', '', 12)

    # 1. Filtros Aplicados
    pdf.set_font('helvetica', 'B', 12)
    pdf.cell(0, 10, 'Filtros Aplicados:', new_x="LMARGIN", new_y="NEXT")
    pdf.set_font('helvetica', '', 10)
    if filtros:
        for key, value in filtros.items():
            pdf.cell(0, 6, f"{key.capitalize()}: {value}", new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.cell(0, 6, "Ninguno (Mostrando todo)", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    # 2. Resumen Estadístico
    pdf.set_font('helvetica', 'B', 12)
    pdf.cell(0, 10, 'Resumen Estadístico', new_x="LMARGIN", new_y="NEXT")
    pdf.set_font('helvetica', '', 10)
    pdf.cell(0, 6, f"Total de Viajes: {total_viajes}", new_x="LMARGIN", new_y="NEXT")
    
    if most_used:
        vehiculo_str = f"{most_used['vehiculo_solicita__marca']} {most_used['vehiculo_solicita__modelo']} ({most_used['vehiculo_solicita__patente']})"
        pdf.cell(0, 6, f"Vehículo Más Utilizado: {vehiculo_str} ({most_used['count']} viajes)", new_x="LMARGIN", new_y="NEXT")
    
    pdf.ln(5)

    # 3. Detalles por Vehículo (Table)
    pdf.set_font('helvetica', 'B', 12)
    pdf.cell(0, 10, 'Detalle por Vehículo', new_x="LMARGIN", new_y="NEXT")
    
    # Table Header
    pdf.set_font('helvetica', 'B', 10)
    pdf.set_fill_color(200, 220, 255)
    pdf.cell(40, 7, 'Patente', border=1, fill=True)
    pdf.cell(60, 7, 'Vehículo', border=1, fill=True)
    pdf.cell(30, 7, 'Viajes', border=1, fill=True)
    pdf.cell(40, 7, 'Distancia (km)', border=1, fill=True, new_x="LMARGIN", new_y="NEXT")
    
    # Table Body
    pdf.set_font('helvetica', '', 10)
    for v in vehiculos_stats:
        if v.num_viajes > 0:
            pdf.cell(40, 7, str(v.patente), border=1)
            pdf.cell(60, 7, f"{v.marca} {v.modelo}", border=1)
            pdf.cell(30, 7, str(v.num_viajes), border=1)
            distancia = v.distancia_total if v.distancia_total else 0
            pdf.cell(40, 7, f"{distancia} km", border=1, new_x="LMARGIN", new_y="NEXT")
    
    pdf.ln(10)

    # 4. Listado de Solicitudes (Table)
    pdf.set_font('helvetica', 'B', 12)
    pdf.cell(0, 10, 'Listado de Solicitudes', new_x="LMARGIN", new_y="NEXT")

    # Table Header
    pdf.set_font('helvetica', 'B', 9)
    pdf.set_fill_color(200, 220, 255)
    
    # Widths
    w_id = 15
    w_fecha = 25
    w_solicitante = 45
    w_vehiculo = 45
    w_km = 30
    w_estado = 30
    
    pdf.cell(w_id, 7, 'ID', border=1, fill=True)
    pdf.cell(w_fecha, 7, 'Fecha', border=1, fill=True)
    pdf.cell(w_solicitante, 7, 'Solicitante', border=1, fill=True)
    pdf.cell(w_vehiculo, 7, 'Vehículo', border=1, fill=True)
    pdf.cell(w_km, 7, 'Km Recorrido', border=1, fill=True)
    pdf.cell(w_estado, 7, 'Estado', border=1, fill=True, new_x="LMARGIN", new_y="NEXT")

    pdf.set_font('helvetica', '', 8)
    for s in solicitudes:
        pdf.cell(w_id, 7, str(s.id), border=1)
        pdf.cell(w_fecha, 7, str(s.fecha), border=1)
        
        solicitante = f"{s.usuario_solicita.nombre}"[:25] # Truncate if too long
        pdf.cell(w_solicitante, 7, solicitante, border=1)
        
        vehiculo = f"{s.vehiculo_solicita.patente}"
        pdf.cell(w_vehiculo, 7, vehiculo, border=1)
        
        km_diff = 0
        if s.kilometraje_llegada and s.kilometraje_salida:
            km_diff = s.kilometraje_llegada - s.kilometraje_salida
        pdf.cell(w_km, 7, f"{km_diff} km", border=1)
        
        pdf.cell(w_estado, 7, str(s.estado), border=1, new_x="LMARGIN", new_y="NEXT")


    response = HttpResponse(bytes(pdf.output()), content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="reporte_uso.pdf"'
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

            # Use the vehicle's current mileage as exit mileage (no manual input)
            vehiculo = solicitud.vehiculo_solicita
            km_salida = vehiculo.kilometraje_actual or 0
            registro.kilometraje = km_salida

            # Simulated Image Logic
            if not registro.imagen_panel:
                dummy_content = b'Simulated Image Content'
                registro.imagen_panel.save('simulated_dashboard_exit.txt', ContentFile(dummy_content), save=False)

            registro.save()
            
            # Update Vehicle Status to EN_USO
            vehiculo.estado = 'EN_USO'
            vehiculo.fecha_cambio_estado = now_local
            vehiculo.save()
            
            # Update Solicitud Status to EN_CURSO and save exit mileage
            solicitud.estado = 'EN_CURSO'
            solicitud.validado_salida = True
            solicitud.fecha_salida_guardia = now_local
            solicitud.kilometraje_salida = km_salida
            solicitud.save()
            
            return redirect('garaje:homeGuardia')
    else:
        form = RegistroSalidaForm()
        
    return render(request, 'registrarSalida.html', {
        'solicitud': solicitud,
        'form': form,
        'km_actual': solicitud.vehiculo_solicita.kilometraje_actual,
    })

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
            kilometraje_llegada = request.POST.get('kilometraje_llegada')
            imagen = request.FILES.get('imagen_panel')
            
            if kilometraje_llegada:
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
                
                if imagen:
                    registro.imagen_panel = imagen
                else:
                    dummy_content = b'Simulated Image Content'
                    registro.imagen_panel.save('simulated_dashboard_entry.txt', ContentFile(dummy_content), save=False)

                registro.save()
                
                # Update Solicitud Status and arrival mileage
                solicitud.estado = 'FINALIZADO'
                solicitud.kilometraje_llegada = km
                solicitud.save()
                
                # Update Vehicle Status and store new mileage for future trips
                vehiculo = solicitud.vehiculo_solicita
                vehiculo.estado = 'DISPONIBLE'
                vehiculo.kilometraje_actual = km  # Save as vehicle's current odometer
                vehiculo.save()
                print(f"DEBUG: Llegada validada. Km actualizado a {km} para vehículo {vehiculo.patente}")
                return redirect('garaje:homeGuardia')

        except Exception as e:
            print(f"ERROR en validar_llegada: {e}")
            
    return render(request, 'validarLlegada.html', {'solicitud': solicitud})

def detalle_solicitud(request, id):
    solicitud = get_object_or_404(Solicitud, id=id)
    km_recorrido = None
    if solicitud.kilometraje_llegada and solicitud.kilometraje_salida:
        km_recorrido = solicitud.kilometraje_llegada - solicitud.kilometraje_salida
    return render(request, 'detalleSolicitud.html', {
        'solicitud': solicitud,
        'km_recorrido': km_recorrido,
    })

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
            hora_llegada=(timezone.now() + timedelta(hours=1)).time(), 
            destino=destino,
            tarea='Salida Manual (Guardia)',
            estado='EN_CURSO',
            validado_salida=True,
            fecha_salida_guardia=timezone.now(),
            kilometraje_salida=vehiculo.kilometraje_actual or 0  # Auto from vehicle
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


# ============================================================
# MANTENEDOR VIEWS
# ============================================================

from datetime import date

def homeMantenedor(request):
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return redirect('garaje:inicio')
    usuario = get_object_or_404(Usuario_ClaveUnica, id=usuario_id)
    if usuario.rol != 'Mantenedor':
        return redirect('garaje:inicio')

    # Alertas pendientes (generadas por checklists con falla)
    alertas = AlertaMantencion.objects.filter(resuelta=False).order_by('-fecha_alerta').select_related('vehiculo', 'checklist__solicitud')

    # Vehiculos actualmente EN_MANTENCION
    vehiculos_en_mantencion = Vehiculo.objects.filter(estado='EN_MANTENCION')

    # Vehiculos que necesitan revision: sin mantencion o ultima hace mas de 90 dias
    hoy = date.today()
    from datetime import timedelta
    fecha_limite = hoy - timedelta(days=90)
    vehiculos_revision = Vehiculo.objects.filter(
        estado__in=['DISPONIBLE', 'NO_DISPONIBLE']
    ).filter(
        Q(ultima_mantencion__isnull=True) | Q(ultima_mantencion__lte=fecha_limite)
    )

    return render(request, 'homeMantenedor.html', {
        'usuario': usuario,
        'alertas': alertas,
        'vehiculos_en_mantencion': vehiculos_en_mantencion,
        'vehiculos_revision': vehiculos_revision,
    })


def vehiculos_mantenedor(request):
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return redirect('garaje:inicio')
    usuario = get_object_or_404(Usuario_ClaveUnica, id=usuario_id)
    if usuario.rol != 'Mantenedor':
        return redirect('garaje:inicio')

    hoy = date.today()
    from datetime import timedelta
    fecha_limite = hoy - timedelta(days=90)

    vehiculos = Vehiculo.objects.all().order_by('estado', 'patente')
    vehiculos_info = []
    for v in vehiculos:
        necesita_revision = (
            v.ultima_mantencion is None or v.ultima_mantencion <= fecha_limite
        )
        dias_desde_mantencion = None
        if v.ultima_mantencion:
            dias_desde_mantencion = (hoy - v.ultima_mantencion).days
        alertas_activas = v.alertas_mantencion.filter(resuelta=False).count()
        vehiculos_info.append({
            'vehiculo': v,
            'necesita_revision': necesita_revision,
            'dias_desde_mantencion': dias_desde_mantencion,
            'alertas_activas': alertas_activas,
        })

    return render(request, 'vehiculosMantenedor.html', {
        'usuario': usuario,
        'vehiculos_info': vehiculos_info,
    })


def responder_checklist(request, solicitud_id):
    """Funcionario/Representante responde el checklist de estado del vehiculo."""
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return redirect('garaje:inicio')
    usuario = get_object_or_404(Usuario_ClaveUnica, id=usuario_id)

    solicitud = get_object_or_404(Solicitud, id=solicitud_id)

    # Only the requesting user can fill the checklist, and only when APROBADO
    if solicitud.usuario_solicita != usuario:
        return redirect('garaje:inicio')
    if solicitud.estado != 'APROBADO':
        if usuario.rol == 'Funcionario-representante':
            return redirect('garaje:homeRepresentante')
        return redirect('garaje:homeFuncionario')

    # If already answered, redirect back
    if hasattr(solicitud, 'checklist'):
        if usuario.rol == 'Funcionario-representante':
            return redirect('garaje:homeRepresentante')
        return redirect('garaje:homeFuncionario')

    from .forms import ChecklistForm
    if request.method == 'POST':
        form = ChecklistForm(request.POST)
        if form.is_valid():
            checklist = form.save(commit=False)
            checklist.solicitud = solicitud

            # Determine if there is any fault
            fallas = []
            if not checklist.luces_ok:
                fallas.append('Luces')
            if not checklist.frenos_ok:
                fallas.append('Frenos')
            if not checklist.neumaticos_ok:
                fallas.append('Neumáticos')
            if not checklist.motor_ok:
                fallas.append('Motor')
            if not checklist.carroceria_ok:
                fallas.append('Carrocería')

            checklist.tiene_falla = len(fallas) > 0
            checklist.save()

            # Auto-generate maintenance alert if there are faults
            if checklist.tiene_falla:
                descripcion_falla = f"Fallas reportadas en solicitud #{solicitud.id} (Vehículo {solicitud.vehiculo_solicita.patente}): {', '.join(fallas)}."
                if checklist.observaciones:
                    descripcion_falla += f" Observaciones: {checklist.observaciones}"
                AlertaMantencion.objects.create(
                    vehiculo=solicitud.vehiculo_solicita,
                    checklist=checklist,
                    descripcion=descripcion_falla,
                )

            if usuario.rol == 'Funcionario-representante':
                return redirect('garaje:homeRepresentante')
            return redirect('garaje:homeFuncionario')
    else:
        form = ChecklistForm()

    return render(request, 'checklistSolicitud.html', {
        'usuario': usuario,
        'solicitud': solicitud,
        'form': form,
    })


def cambiar_estado_mantencion(request, vehiculo_id):
    """Mantenedor pone/quita un vehiculo de estado EN_MANTENCION."""
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return redirect('garaje:inicio')
    usuario = get_object_or_404(Usuario_ClaveUnica, id=usuario_id)
    if usuario.rol != 'Mantenedor':
        return redirect('garaje:inicio')

    vehiculo = get_object_or_404(Vehiculo, id=vehiculo_id)

    if request.method == 'POST':
        accion = request.POST.get('accion')
        alerta_id = request.POST.get('alerta_id')

        if accion == 'poner_mantencion':
            tipo_mantencion = request.POST.get('tipo_mantencion', 'CORRECTIVA')
            vehiculo.estado = 'EN_MANTENCION'
            vehiculo.fecha_cambio_estado = timezone.now()
            vehiculo.save()
            # Mark associated alert as resolved if provided
            if alerta_id:
                alerta = AlertaMantencion.objects.filter(id=alerta_id).first()
                if alerta:
                    alerta.resuelta = True
                    alerta.save()
            # Create a Mantencion record with the selected type
            from .models import Mantencion
            Mantencion.objects.create(
                vehiculo=vehiculo,
                usuario=usuario,
                fecha=timezone.now().date(),
                tipo_mantencion=tipo_mantencion,
                descripcion=f'Mantención {tipo_mantencion.lower()} iniciada por Mantenedor.',
            )
        elif accion == 'liberar':
            # Check documentation before making available
            if vehiculo.check_documentacion():
                vehiculo.estado = 'DISPONIBLE'
            else:
                vehiculo.estado = 'NO_DISPONIBLE'
            vehiculo.fecha_cambio_estado = timezone.now()
            vehiculo.save()

    return redirect('garaje:homeMantenedor')


def registrar_mantencion(request, vehiculo_id):
    """Mantenedor registra que se realizo mantencion al vehiculo."""
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return redirect('garaje:inicio')
    usuario = get_object_or_404(Usuario_ClaveUnica, id=usuario_id)
    if usuario.rol != 'Mantenedor':
        return redirect('garaje:inicio')

    vehiculo = get_object_or_404(Vehiculo, id=vehiculo_id)

    if request.method == 'POST':
        vehiculo.ultima_mantencion = date.today()
        # If vehicle was EN_MANTENCION, set it back to available
        if vehiculo.estado == 'EN_MANTENCION':
            if vehiculo.check_documentacion():
                vehiculo.estado = 'DISPONIBLE'
            else:
                vehiculo.estado = 'NO_DISPONIBLE'
        vehiculo.fecha_cambio_estado = timezone.now()
        vehiculo.save()

        # Also create a Mantencion record
        from .models import Mantencion
        Mantencion.objects.create(
            vehiculo=vehiculo,
            usuario=usuario,
            fecha=date.today(),
            descripcion='Mantención registrada por Mantenedor.',
        )

    return redirect('garaje:homeMantenedor')
