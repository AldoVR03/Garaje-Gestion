from django.urls import path
from . import views

app_name = 'garaje'

urlpatterns = [
    path('', views.inicioSesion, name='inicio'),
    path('recuperar_clave/', views.recuperar_clave, name='recuperar_clave'),
    path('resetear_clave/<uidb64>/<token>/', views.reset_clave_confirmacion, name='reset_clave_confirmacion'),
    path('homeAdmin/', views.homeAdmin, name='homeAdmin'),
    path('vehiculosAdmin/', views.admin_vehiculos, name='admin_vehiculos'),
    path('vehiculosAdmin/crear/', views.crear_vehiculo, name='crear_vehiculo'),
    path('vehiculosAdmin/editar/<int:id>/', views.editar_vehiculo, name='editar_vehiculo'),
    path('vehiculosAdmin/eliminar/<int:id>/', views.eliminar_vehiculo, name='eliminar_vehiculo'),
    path('vehiculosAdmin/documentos/<int:id>/', views.subir_documentos, name='subir_documentos'),
    path('usuariosAdmin/', views.admin_usuario, name='admin_usuario'),
    path('usuariosAdmin/crear/', views.crear_usuario, name='crear_usuario'),
    path('usuariosAdmin/editar/<int:id>/', views.editar_usuario, name='editar_usuario'),
    path('usuariosAdmin/eliminar/<int:id>/', views.eliminar_usuario, name='eliminar_usuario'),
    path('vehiculosAdmin/cambiar_estado/<int:id>/', views.cambiar_estado_vehiculo, name='cambiar_estado_vehiculo'),
    path('mantencionesAdmin/', views.admin_mantenciones, name='admin_mantenciones'),
    path('solicitudesAdmin/', views.admin_solicitudes, name='admin_solicitudes'),
    path('solicitudesAdmin/', views.admin_solicitudes, name='admin_solicitudes'),
    path('solicitudesAdmin/gestionar/<int:id>/', views.gestionar_solicitud, name='gestionar_solicitud'),
    path('reporteUso/', views.reporte_uso, name='reporte_uso'),
    path('reporteUso/pdf/', views.reporte_uso_pdf, name='reporte_uso_pdf'),
    path('admin_registros_relleno/', views.admin_solo_registros_relleno, name='admin_solo_registros_relleno'),
    path('admin_registros_relleno/pdf/', views.admin_solo_registros_relleno_pdf, name='admin_solo_registros_relleno_pdf'),
    # Admin Relleno URLs
    path('homeAdminRelleno/', views.homeAdminRelleno, name='homeAdminRelleno'),
    path('relleno/empresas/', views.admin_relleno_empresas, name='admin_relleno_empresas'),
    path('relleno/empresas/<int:id>/eliminar/', views.admin_relleno_empresa_eliminar, name='admin_relleno_empresa_eliminar'),
    path('relleno/transportistas/', views.admin_relleno_transportistas, name='admin_relleno_transportistas'),
    path('relleno/transportistas/<int:id>/eliminar/', views.admin_relleno_transportista_eliminar, name='admin_relleno_transportista_eliminar'),
    path('relleno/vehiculos/', views.admin_relleno_vehiculos, name='admin_relleno_vehiculos'),
    path('relleno/vehiculos/<int:id>/eliminar/', views.admin_relleno_vehiculo_eliminar, name='admin_relleno_vehiculo_eliminar'),
    path('relleno/productos/', views.admin_relleno_productos, name='admin_relleno_productos'),
    path('relleno/productos/<int:id>/eliminar/', views.admin_relleno_producto_eliminar, name='admin_relleno_producto_eliminar'),
    path('relleno/registros/', views.admin_relleno_registros, name='admin_relleno_registros'),
    path('relleno/registros/pdf/', views.admin_relleno_registros_pdf, name='admin_relleno_registros_pdf'),
    path('relleno/boletas/', views.admin_relleno_boletas, name='admin_relleno_boletas'),
    path('relleno/boletas/<int:id>/pdf/', views.boleta_relleno_pdf, name='boleta_relleno_pdf'),
    # Funcionario URLs
    path('homeFuncionario/', views.homeFuncionario, name='homeFuncionario'),
    path('vehiculosFuncionario/', views.vehiculos_funcionario, name='vehiculos_funcionario'),
    path('crearSolicitud/', views.crear_solicitud, name='crear_solicitud'),
    path('solicitudes/iniciar/<int:id>/', views.iniciar_viaje, name='iniciar_viaje'),
    path('solicitudes/area/', views.gestionar_solicitudes_area, name='gestionar_solicitudes_area'),
    # Representante URLs
    path('homeRepresentante/', views.homeRepresentante, name='homeRepresentante'),
    path('vehiculosRepresentante/', views.vehiculos_representante, name='vehiculos_representante'),
    # Guardia URLs
    path('homeGuardia/', views.homeGuardia, name='homeGuardia'),

    path('historialSalidas/', views.historial_salidas, name='historial_salidas'),
    path('validarSalida/<int:id>/', views.validar_salida, name='validar_salida'),
    path('validarLlegada/<int:id>/', views.validar_llegada, name='validar_llegada'),
    path('detalleSolicitud/<int:id>/', views.detalle_solicitud, name='detalle_solicitud'),
    path('registrarSalidaManual/', views.registrar_salida_manual, name='registrar_salida_manual'),
    # Mantenedor URLs
    path('homeMantenedor/', views.homeMantenedor, name='homeMantenedor'),
    path('vehiculosMantenedor/', views.vehiculos_mantenedor, name='vehiculos_mantenedor'),
    path('checklist/<int:solicitud_id>/', views.responder_checklist, name='responder_checklist'),
    path('mantencion/cambiar/<int:vehiculo_id>/', views.cambiar_estado_mantencion, name='cambiar_estado_mantencion'),
    path('mantencion/registrar/<int:vehiculo_id>/', views.registrar_mantencion, name='registrar_mantencion'),
]
