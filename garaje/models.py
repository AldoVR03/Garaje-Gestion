from django.db import models

class Vehiculo(models.Model):
    patente = models.CharField(max_length=6, unique=True)
    vehiculoTipo = models.CharField(max_length=50)
    color = models.CharField(max_length=50)
    propietario = models.CharField(max_length=50)
    departamento = models.CharField(max_length=50)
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
    ]
    estado = models.CharField(max_length=20, choices=estado_choices, default='DISPONIBLE')
    fecha_cambio_estado = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    def __str__(self):
        return self.patente

class Usuario_ClaveUnica(models.Model):
    rut =models.CharField(max_length=12, unique=True)
    correo = models.EmailField(max_length=50, unique=True)
    rol = models.CharField(max_length=50)
    nombre = models.CharField(max_length=50)
    area = models.CharField(max_length=100, blank=True, null=True)

    def __str__(self):
        return f"{self.nombre} ({self.rut})"

class Solicitud(models.Model):
    destino = models.CharField(max_length=50)
    fecha = models.DateField()
    hora_salida = models.TimeField()
    hora_llegada = models.TimeField()
    razon = models.TextField(max_length=200, null=True, blank=True)
    estado_solicitud = [
        ('PENDIENTE', 'Pendiente'),
        ('APROBADO', 'Aprobado'),
        ('RECHAZADO', 'Rechazado'),
    ]
    estado = models.CharField(max_length=50, choices=estado_solicitud, default='PENDIENTE')
    tarea = models.CharField(max_length=50)
    #FK
    usuario_solicita = models.ForeignKey(Usuario_ClaveUnica, on_delete=models.CASCADE)
    vehiculo_solicita = models.ForeignKey(Vehiculo, on_delete=models.CASCADE)
    
    def __str__(self):
        return f"{self.id} - {self.vehiculo_solicita.patente}"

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
    combustible = models.IntegerField()
    #FK
    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.CASCADE)
    usuario = models.ForeignKey(Usuario_ClaveUnica, on_delete=models.CASCADE)

    def __str__(self):
        return f"{self.id} - {self.vehiculo.patente}"
    
    def obtener_resumen(self):
        return f"{self.tipo_registro} - Km: {self.kilometraje} - Comb: {self.combustible}%"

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

class Factura_combustible(models.Model):
    numero_factura = models.CharField(max_length=50)
    fecha_factura = models.DateField()
    monto = models.IntegerField()
    litros = models.IntegerField()

    archivo_factura = models.FileField(upload_to='factura_combustible/', null=True, blank=True)
    #fk
    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.CASCADE)
    usuario = models.ForeignKey(Usuario_ClaveUnica, on_delete=models.CASCADE)

    registro = models.ForeignKey(Registro, on_delete=models.SET_NULL, null=True, blank=True)

class Documento(models.Model):
    documento_circulacion = models.FileField(upload_to='permiso_circulacion/', null=True, blank=True)
    fecha_vencimiento_circulacion = models.DateTimeField(null=True, blank=True)
    
    documento_revision= models.FileField(upload_to='revision_tecnica/', null=True, blank=True)
    fecha_vencimiento_revision = models.DateTimeField(null=True, blank=True)
    
    documento_seguro = models.FileField(upload_to='seguro_obligatorio/', null=True, blank=True)
    fecha_vencimiento_seguro = models.DateTimeField(null=True, blank=True)
    
    #fk
    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.CASCADE)

class Mantencion(models.Model):
    documento_mantencion = models.FileField(upload_to='mantencion/', null=True, blank=True)
    factura_mantencion = models.FileField(upload_to='factura_mantencion/', null=True, blank=True)
    fecha = models.DateField(null=True, blank=True)
    descripcion = models.TextField(max_length=200, null=True, blank=True)
    
    #fk
    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.CASCADE)
    usuario = models.ForeignKey(Usuario_ClaveUnica, on_delete=models.CASCADE)