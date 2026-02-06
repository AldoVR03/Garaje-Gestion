from django import forms
from .models import Usuario_ClaveUnica, Vehiculo, Documento, Solicitud

class UsuarioForm(forms.ModelForm):
    ROL_CHOICES = [
        ('Funcionario', 'Funcionario'),
        ('Conductor', 'Conductor'),
        ('Supervisor', 'Supervisor'),
    ]
    
    rol = forms.ChoiceField(choices=ROL_CHOICES, widget=forms.Select)
    
    class Meta:
        model = Usuario_ClaveUnica
        fields = ['rut','correo','rol','nombre','area']
    
    def clean_rut(self):
        rut = self.cleaned_data.get('rut', '')
        # Remove any existing formatting
        rut = rut.replace('.', '').replace('-', '').strip()
        
        # Validate it's numeric (except last digit which can be K)
        if len(rut) < 2:
            raise forms.ValidationError("RUT inválido")
        
        # Format as XX.XXX.XXX-X
        if len(rut) >= 2:
            verificador = rut[-1]
            numero = rut[:-1]
            
            # Add thousand separators
            numero_formateado = ""
            for i, digit in enumerate(reversed(numero)):
                if i > 0 and i % 3 == 0:
                    numero_formateado = "." + numero_formateado
                numero_formateado = digit + numero_formateado
            
            rut = f"{numero_formateado}-{verificador}"
        
        return rut

class VehiculoForm(forms.ModelForm):
    class Meta:
        model = Vehiculo
        fields = ['patente','modelo','marca','vehiculoTipo', 'propietario', 'departamento', 'año', 'color', 'motor', 'chasisVIN', 'tasacion', 'codigo']
    
    def clean_patente(self):
        patente = self.cleaned_data.get('patente', '')
        return patente.upper()

class DocumentoForm(forms.ModelForm):
    class Meta:
        model = Documento
        fields = ['documento_circulacion', 'fecha_vencimiento_circulacion',
                  'documento_revision', 'fecha_vencimiento_revision',
                  'documento_seguro', 'fecha_vencimiento_seguro']
        widgets = {
            'fecha_vencimiento_circulacion': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
            'fecha_vencimiento_revision': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
            'fecha_vencimiento_seguro': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        }

from .models import Factura_combustible

class FacturaCombustibleForm(forms.ModelForm):
    class Meta:
        model = Factura_combustible
        fields = ['numero_factura', 'fecha_factura', 'monto', 'litros', 'archivo_factura', 'vehiculo', 'usuario']
        widgets = {
            'fecha_factura': forms.DateInput(attrs={'type': 'date'}),
            'numero_factura': forms.NumberInput(attrs={'min': '0'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Filter to show only available vehicles
        self.fields['vehiculo'].queryset = Vehiculo.objects.filter(estado='DISPONIBLE')

class SolicitudForm(forms.ModelForm):
    class Meta:
        model = Solicitud
        fields = ['vehiculo_solicita', 'fecha', 'hora_salida', 'hora_llegada', 'destino', 'tarea', 'razon']
        widgets = {
            'fecha': forms.DateInput(attrs={'type': 'date'}),
            'hora_salida': forms.TimeInput(attrs={'type': 'time'}),
            'hora_llegada': forms.TimeInput(attrs={'type': 'time'}),
            'razon': forms.Textarea(attrs={'rows': 3}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only show available vehicles for selection
        self.fields['vehiculo_solicita'].queryset = Vehiculo.objects.filter(estado='DISPONIBLE')
        # Add basic styling class to all fields
        for field in self.fields:
            self.fields[field].widget.attrs['class'] = 'form-control'

