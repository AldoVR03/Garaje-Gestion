from django.urls import path
from . import views

app_name = 'garaje'

urlpatterns = [
    path('', views.inicioSesion, name='inicio'),
    path('homeAdmin/', views.homeAdmin, name='homeAdmin'),
    path('vehiculosAdmin/', views.admin_vehiculos, name='admin_vehiculos'),
    path('vehiculosAdmin/editar/<int:id>/', views.editar_vehiculo, name='editar_vehiculo'),
    path('vehiculosAdmin/eliminar/<int:id>/', views.eliminar_vehiculo, name='eliminar_vehiculo'),
    path('vehiculosAdmin/documentos/<int:id>/', views.subir_documentos, name='subir_documentos'),
    path('usuariosAdmin/', views.admin_usuario, name='admin_usuario'),
    path('usuariosAdmin/editar/<int:id>/', views.editar_usuario, name='editar_usuario'),
    path('usuariosAdmin/eliminar/<int:id>/', views.eliminar_usuario, name='eliminar_usuario'),
    path('vehiculosAdmin/cambiar_estado/<int:id>/', views.cambiar_estado_vehiculo, name='cambiar_estado_vehiculo'),
    path('combustibleAdmin/', views.admin_combustible, name='admin_combustible'),
    path('mantencionesAdmin/', views.admin_mantenciones, name='admin_mantenciones'),
    path('reporteCombustible/', views.reporte_combustible, name='reporte_combustible'),
    path('solicitudesAdmin/', views.admin_solicitudes, name='admin_solicitudes'),
    path('solicitudesAdmin/gestionar/<int:id>/', views.gestionar_solicitud, name='gestionar_solicitud'),
    path('reporteUso/', views.reporte_uso, name='reporte_uso'),
    # Funcionario URLs
    path('homeFuncionario/', views.homeFuncionario, name='homeFuncionario'),
    path('vehiculosFuncionario/', views.vehiculos_funcionario, name='vehiculos_funcionario'),
    path('crearSolicitud/', views.crear_solicitud, name='crear_solicitud'),
]

