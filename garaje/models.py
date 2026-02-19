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
    tasacion = models.IntegerField()
    estado_choices = [
        ('DISPONIBLE', 'Disponible'),
        ('NO_DISPONIBLE', 'No Disponible'),
        ('EN_USO', 'En Uso'),
        ('FALTA_DOCUMENTACION', 'Falta de Documentación'),
    ]
    estado = models.CharField(max_length=20, choices=estado_choices, default='FALTA_DOCUMENTACION')
    fecha_cambio_estado = models.DateTimeField(auto_now_add=True, null=True, blank=True)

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
    ]
    rol = models.CharField(max_length=50, choices=rol_choices)
    nombre = models.CharField(max_length=50)
    # Reuse choices from Vehiculo for consistency
    area = models.CharField(max_length=100, choices=Vehiculo.departamento_choices, blank=True, null=True)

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
    documento_mantencion = models.FileField(upload_to='mantencion/', null=True, blank=True)
    factura_mantencion = models.FileField(upload_to='factura_mantencion/', null=True, blank=True)
    fecha = models.DateField(null=True, blank=True)
    descripcion = models.TextField(max_length=200, null=True, blank=True)
    
    #fk
    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.CASCADE)
    usuario = models.ForeignKey(Usuario_ClaveUnica, on_delete=models.CASCADE)