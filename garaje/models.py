from django.db import models

class Vehiculo(models.Model):
    patente = models.CharField(max_length=6, unique=True)
    vehiculoTipo = models.CharField(max_length=50)
    color = models.CharField(max_length=50)
    propietario = models.CharField(max_length=50)
    departamento_choices = [
        ('Alcaldía', 'Alcaldía'),
        ('Administración Municipal', 'Administración Municipal'),
        ('Secretaría Municipal', 'Secretaría Municipal'),
        ('Dirección de Administración y Finanzas', 'Dirección de Administración y Finanzas'),
        ('Dirección de Control', 'Dirección de Control'),
        ('SECPLAN', 'SECPLAN'),
        ('DIDECO', 'DIDECO'),
        ('Dirección de Obras Municipales (DOM)', 'Dirección de Obras Municipales (DOM)'),
        ('Dirección de Tránsito', 'Dirección de Tránsito'),
        ('Juzgado de Policía Local', 'Juzgado de Policía Local'),
        ('Asesoría Jurídica', 'Asesoría Jurídica'),
        ('Informática', 'Informática'),
        ('Operaciones', 'Operaciones'),
        ('Seguridad Ciudadana', 'Seguridad Ciudadana'),
        ('Garaje', 'Garaje'),
        ('Departamento Social', 'Departamento Social'),
        ('Salud', 'Salud'),
        ('Educación', 'Educación'),
    ]
    departamento = models.CharField(max_length=50, choices=departamento_choices, default='DIDECO')
    año = models.IntegerField()
    marca = models.CharField(max_length=50)
    modelo = models.CharField(max_length=50)
    motor = models.CharField(max_length=50)
    chasisVIN = models.CharField(max_length=50)
    codigo = models.CharField(max_length=50)
    tasacion = models.BigIntegerField(default=0)
    estado_choices = [
        ('DISPONIBLE', 'Disponible'),
        ('NO_DISPONIBLE', 'No Disponible'),
        ('EN_USO', 'En Uso'),
        ('FALTA_DOCUMENTACION', 'Falta de Documentación'),
        ('EN_MANTENCION', 'En Mantención'),
    ]
    estado = models.CharField(max_length=20, choices=estado_choices, default='FALTA_DOCUMENTACION')
    ultima_mantencion = models.DateField(null=True, blank=True)
    fecha_cambio_estado = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    kilometraje_actual = models.IntegerField(null=True, blank=True)  # Odómetro actual del vehículo

    def check_documentacion(self):
        """
        Checks if the vehicle has all required documents.
        Returns True if all documents are present, False otherwise.
        Updates status to FALTA_DOCUMENTACION if missing.
        """
        try:
            documentos = self.documento_set.first()
            if not documentos:
                missing = True
            else:
                missing = not (documentos.documento_circulacion and 
                             documentos.documento_revision and 
                             documentos.documento_seguro)
            
            if missing:
                if self.estado != 'FALTA_DOCUMENTACION':
                    self.estado = 'FALTA_DOCUMENTACION'
                    self.save()
                return False
            # If documents are present and status was FALTA_DOCUMENTACION, 
            # we might want to set it to DISPONIBLE, but let's be careful not to override EN_USO
            elif self.estado == 'FALTA_DOCUMENTACION':
                self.estado = 'DISPONIBLE'
                self.save()
            return True
        except Exception as e:
            print(f"Error checking documentation for {self.patente}: {e}")
            return False

    def __str__(self):
        return self.patente

class Usuario_ClaveUnica(models.Model):
    rut =models.CharField(max_length=12, unique=True)
    correo = models.EmailField(max_length=50, unique=True)
    rol_choices = [
        ('Funcionario', 'Funcionario'),
        ('Funcionario-representante', 'Funcionario-representante'),
        ('Conductor', 'Conductor'),
        ('Supervisor', 'Supervisor'),
        ('Guardia', 'Guardia'),
        ('Admin', 'Administrador'),
        ('Mantenedor', 'Mantenedor'),
        ('Admin relleno', 'Admin Relleno'),
    ]
    rol = models.CharField(max_length=50, choices=rol_choices)
    nombre = models.CharField(max_length=50)
    # Reuse choices from Vehiculo for consistency
    area = models.CharField(max_length=100, choices=Vehiculo.departamento_choices, blank=True, null=True)
    # Campo de contraseña hasheada (PBKDF2-SHA256 via Django)
    clave_hash = models.CharField(max_length=128, blank=True, default='')

    def __str__(self):
        return f"{self.nombre} ({self.rut})"

class Solicitud(models.Model):
    destino = models.CharField(max_length=50)
    fecha = models.DateField()
    hora_salida = models.TimeField()
    hora_llegada = models.TimeField()
    estado_solicitud = [
        ('PENDIENTE', 'Pendiente'),
        ('APROBADO', 'Aprobado'),
        ('RECHAZADO', 'Rechazado'),
        ('EN_CURSO', 'En Curso'),
        ('POR_VALIDAR_LLEGADA', 'Por Validar Llegada'),
        ('FINALIZADO', 'Finalizado'),
    ]
    estado = models.CharField(max_length=50, choices=estado_solicitud, default='PENDIENTE')
    motivo_rechazo = models.TextField(blank=True, null=True)
    tarea = models.CharField(max_length=50)
    
    # Mileage Tracking
    kilometraje_salida = models.IntegerField(null=True, blank=True)
    kilometraje_llegada = models.IntegerField(null=True, blank=True)
    
    # Guardia Validation
    validado_salida = models.BooleanField(default=False)
    fecha_salida_guardia = models.DateTimeField(null=True, blank=True)

    #FK
    usuario_solicita = models.ForeignKey(Usuario_ClaveUnica, on_delete=models.CASCADE)
    vehiculo_solicita = models.ForeignKey(Vehiculo, on_delete=models.CASCADE)
    
    def __str__(self):
        return f"{self.id} - {self.vehiculo_solicita.patente}"

    def get_llegada_real(self):
        if self.estado == 'FINALIZADO' and self.kilometraje_llegada:
            # Import here to avoid potential circular/order issues, though usually safe at runtime
            from .models import Registro 
            registro = Registro.objects.filter(
                vehiculo=self.vehiculo_solicita,
                usuario=self.usuario_solicita,
                tipo_registro='ENTRADA',
                kilometraje=self.kilometraje_llegada
            ).order_by('-id').first()
            if registro:
                 from datetime import datetime
                 return datetime.combine(registro.fecha_registro, registro.hora_registro)
        return None

class Vehiculo_Asignado(models.Model):
    designado = models.BooleanField(default=False)

    #fk
    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.CASCADE)
    usuario = models.ForeignKey(Usuario_ClaveUnica, on_delete=models.CASCADE)
    

class Registro (models.Model):
    tipo_registro = [
        ('ENTRADA', 'Entrada'),
        ('SALIDA', 'Salida'),
    ]
    fecha_registro = models.DateField()
    hora_registro = models.TimeField()
    tipo_registro = models.CharField(max_length=50, choices=tipo_registro)
    kilometraje = models.IntegerField()
    # New: Image evidence of dashboard
    imagen_panel = models.ImageField(upload_to='registros_panel/', null=True, blank=True)
    #FK
    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.CASCADE)
    usuario = models.ForeignKey(Usuario_ClaveUnica, on_delete=models.CASCADE)

    def __str__(self):
        return f"{self.id} - {self.vehiculo.patente}"
    
    def obtener_resumen(self):
        return f"{self.tipo_registro} - Km: {self.kilometraje}"

class Control_uso(models.Model):
    inspeccion_luz = models.BooleanField(default=False)
    inspeccion_freno = models.BooleanField(default=False)
    inspeccion_neumatico = models.BooleanField(default=False)
    inspeccion_motor = models.BooleanField(default=False)
    inspeccion_accesorios = models.BooleanField(default=False)
    inspeccion_documentacion = models.BooleanField(default=False)
    inspeccion_general = models.BooleanField(default=False)
    observaciones = models.TextField(max_length=50)
    #fk
    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.CASCADE)
    usuario = models.ForeignKey(Usuario_ClaveUnica, on_delete=models.CASCADE)
    registro = models.OneToOneField(Registro, on_delete=models.CASCADE, related_name='inspeccion')


class Documento(models.Model):
    documento_circulacion = models.FileField(upload_to='permiso_circulacion/', null=True, blank=True)
    fecha_vencimiento_circulacion = models.DateTimeField(null=True, blank=True)
    
    documento_revision= models.FileField(upload_to='revision_tecnica/', null=True, blank=True)
    fecha_vencimiento_revision = models.DateTimeField(null=True, blank=True)
    
    documento_seguro = models.FileField(upload_to='seguro_obligatorio/', null=True, blank=True)
    fecha_vencimiento_seguro = models.DateTimeField(null=True, blank=True)
    
    #fk
    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.CASCADE)

from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

@receiver(post_save, sender=Documento)
@receiver(post_delete, sender=Documento)
def update_vehicle_status(sender, instance, **kwargs):
    if instance.vehiculo:
        instance.vehiculo.check_documentacion()

class Mantencion(models.Model):
    tipo_choices = [
        ('CORRECTIVA', 'Correctiva'),
        ('PREVENTIVA', 'Preventiva'),
    ]
    tipo_mantencion = models.CharField(max_length=20, choices=tipo_choices, null=True, blank=True)
    documento_mantencion = models.FileField(upload_to='mantencion/', null=True, blank=True)
    factura_mantencion = models.FileField(upload_to='factura_mantencion/', null=True, blank=True)
    fecha = models.DateField(null=True, blank=True)
    descripcion = models.TextField(max_length=200, null=True, blank=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    #fk
    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.CASCADE)
    usuario = models.ForeignKey(Usuario_ClaveUnica, on_delete=models.CASCADE)


class ChecklistSolicitud(models.Model):
    """Checklist que rellena el Funcionario cuando su solicitud es APROBADA."""
    solicitud = models.OneToOneField(Solicitud, on_delete=models.CASCADE, related_name='checklist')
    luces_ok = models.BooleanField(default=True)
    frenos_ok = models.BooleanField(default=True)
    neumaticos_ok = models.BooleanField(default=True)
    motor_ok = models.BooleanField(default=True)
    carroceria_ok = models.BooleanField(default=True)
    observaciones = models.TextField(blank=True, default='')
    fecha_checklist = models.DateTimeField(auto_now_add=True)
    tiene_falla = models.BooleanField(default=False)  # True si algún ítem fue marcado como malo

    def __str__(self):
        return f"Checklist #{self.solicitud.id} - {'FALLA' if self.tiene_falla else 'OK'}"


class AlertaMantencion(models.Model):
    """Alerta generada automáticamente cuando un checklist detecta una falla."""
    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.CASCADE, related_name='alertas_mantencion')
    checklist = models.ForeignKey(ChecklistSolicitud, on_delete=models.SET_NULL, null=True, blank=True)
    descripcion = models.TextField()
    resuelta = models.BooleanField(default=False)
    fecha_alerta = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Alerta {self.vehiculo.patente} - {'Resuelta' if self.resuelta else 'Pendiente'}"


# ─────────────────────────────────────────────────────────────
# Modelos para el módulo de Relleno (rol Admin relleno)
# ─────────────────────────────────────────────────────────────

class Empresa(models.Model):
    """Empresa transportista."""
    nombre_razon = models.CharField(max_length=150, verbose_name='Empresa')
    razon_social = models.CharField(max_length=150, blank=True, null=True, verbose_name='Razón Social')
    rut = models.CharField(max_length=20, unique=True, verbose_name='RUT empresa')
    giro = models.CharField(max_length=200, verbose_name='Giro')
    direccion = models.CharField(max_length=200, verbose_name='Dirección')
    region = models.CharField(max_length=100, verbose_name='Región')
    pais = models.CharField(max_length=100, default='Chile', verbose_name='País')
    ciudad = models.CharField(max_length=100, verbose_name='Ciudad')
    fono = models.CharField(max_length=20, verbose_name='Fono')

    def __str__(self):
        return f"{self.nombre_razon} ({self.rut})"

    class Meta:
        verbose_name = 'Empresa'
        verbose_name_plural = 'Empresas'


class TransportistaRelleno(models.Model):
    """Transportista (conductor externo) asociado a una empresa de relleno."""
    nombre = models.CharField(max_length=150, verbose_name='Nombre completo')
    rut = models.CharField(max_length=20, unique=True, verbose_name='RUT')
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, verbose_name='Empresa')
    vencimiento_licencia = models.DateField(verbose_name='Vencimiento Licencia de Conducir')

    def __str__(self):
        return f"{self.nombre} ({self.rut})"

    class Meta:
        verbose_name = 'Transportista Relleno'
        verbose_name_plural = 'Transportistas Relleno'


class VehiculoRelleno(models.Model):
    """Camión / vehículo de relleno."""
    ESTADO_CHOICES = [
        ('ACTIVO', 'Activo'),
        ('INACTIVO', 'Inactivo'),
    ]

    patente = models.CharField(max_length=10, unique=True, verbose_name='Patente')
    patente_acople = models.CharField(max_length=10, blank=True, null=True, verbose_name='Patente acople')
    tipo_camion = models.CharField(max_length=100, verbose_name='Tipo de camión')
    largo = models.DecimalField(max_digits=6, decimal_places=2, verbose_name='Largo (m)')
    tamanio = models.CharField(max_length=50, verbose_name='Tamaño')
    numero_ejes = models.PositiveSmallIntegerField(verbose_name='N° ejes')
    estado = models.CharField(max_length=10, choices=ESTADO_CHOICES, default='ACTIVO', verbose_name='Estado')

    def __str__(self):
        return self.patente

    class Meta:
        verbose_name = 'Vehículo Relleno'
        verbose_name_plural = 'Vehículos Relleno'


class Producto(models.Model):
    """Tipo de producto transportado."""
    tipo = models.CharField(max_length=100, verbose_name='Tipo')
    descripcion = models.TextField(verbose_name='Descripción')

    def __str__(self):
        return self.tipo

    class Meta:
        verbose_name = 'Producto'
        verbose_name_plural = 'Productos'


class RegistroRelleno(models.Model):
    """Registro de entrada/salida de vehículos de relleno."""
    MOVIMIENTO_CHOICES = [
        ('ENTRADA', 'Entrada'),
        ('SALIDA', 'Salida'),
    ]

    es_particular = models.BooleanField(default=False, verbose_name='Es Persona Particular')

    # Datos para Empresa
    vehiculo = models.ForeignKey(VehiculoRelleno, on_delete=models.CASCADE, null=True, blank=True, verbose_name='Vehículo Empresa')
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, null=True, blank=True, verbose_name='Empresa')
    transportista = models.ForeignKey(TransportistaRelleno, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='Transportista')

    # Datos para Particular
    patente_particular = models.CharField(max_length=15, blank=True, null=True, verbose_name='Patente Particular')
    conductor_particular = models.CharField(max_length=150, blank=True, null=True, verbose_name='Conductor Particular')

    producto = models.ForeignKey(Producto, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='Producto')
    pesaje = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Pesaje (ton)')
    tipo_movimiento = models.CharField(max_length=10, choices=MOVIMIENTO_CHOICES, verbose_name='Entrada / Salida')
    fecha_hora = models.DateTimeField(verbose_name='Fecha y hora')

    def patente_mostrar(self):
        if self.es_particular:
            return self.patente_particular
        return self.vehiculo.patente if self.vehiculo else "Sin Patente"

    def conductor_mostrar(self):
        if self.es_particular:
            return self.conductor_particular
        return self.transportista.nombre if self.transportista else "Desconocido"
        
    def empresa_mostrar(self):
        if self.es_particular:
            return "PARTICULAR"
        return self.empresa.nombre_razon if self.empresa else "Desconocida"

    def vehiculo_id_safe(self):
        if self.es_particular:
            return f"particular_{self.patente_particular}"
        return str(self.vehiculo.id) if self.vehiculo else ""

    def __str__(self):
        return f"{self.tipo_movimiento} - {self.patente_mostrar()} ({self.fecha_hora:%d/%m/%Y %H:%M})"

    class Meta:
        verbose_name = 'Registro Relleno'
        verbose_name_plural = 'Registros Relleno'
        ordering = ['-fecha_hora']

class BoletaRelleno(models.Model):
    """Boleta autogenerada al registrar una salida."""
    registro_salida = models.OneToOneField(RegistroRelleno, on_delete=models.CASCADE, related_name='boleta', verbose_name='Registro de Salida')
    conductor = models.CharField(max_length=150, verbose_name='Conductor')
    peso_entrada = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Pesaje Entrada (ton)')
    peso_salida = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Pesaje Salida (ton)')
    peso_neto = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Pesaje Neto (ton)')
    fecha_generacion = models.DateTimeField(auto_now_add=True, verbose_name='Fecha de Generación')

    def __str__(self):
        return f"Boleta #{self.id} - {self.registro_salida.vehiculo.patente}"

    class Meta:
        verbose_name = 'Boleta Relleno'
        verbose_name_plural = 'Boletas Relleno'
        ordering = ['-fecha_generacion']