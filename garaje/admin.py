from django.contrib import admin
from .models import Usuario_ClaveUnica

@admin.register(Usuario_ClaveUnica)
class Usuario_ClaveUnicaAdmin(admin.ModelAdmin):
    list_display = ['rut']

