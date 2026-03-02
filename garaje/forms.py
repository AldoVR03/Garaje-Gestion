from django import forms
from .models import Usuario_ClaveUnica, Vehiculo, Documento, Solicitud

class UsuarioForm(forms.ModelForm):
    ROL_CHOICES = [
        ('Funcionario', 'Funcionario'),
        ('Funcionario-representante', 'Funcionario-representante'),
        ('Conductor', 'Conductor'),
        ('Supervisor', 'Supervisor'),
        ('Guardia', 'Guardia'),
        ('Mantenedor', 'Mantenedor'),
        ('Admin relleno', 'Admin Relleno'),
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
        widgets = {
            'tasacion': forms.NumberInput(attrs={
                'placeholder': 'Ej: 15000000',
                'min': '0',
                'class': 'form-control',
                'id': 'id_tasacion',
            }),
        }
        labels = {
            'tasacion': 'Tasación ($)',
        }

    def clean_patente(self):
        patente = self.cleaned_data.get('patente', '')
        return patente.upper()

    def clean_tasacion(self):
        """Acepta el valor numérico y lo valida como entero positivo."""
        valor = self.cleaned_data.get('tasacion')
        if valor is None:
            return 0
        if valor < 0:
            raise forms.ValidationError("La tasación no puede ser negativa.")
        return valor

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


class SolicitudForm(forms.ModelForm):
    class Meta:
        model = Solicitud
        fields = ['vehiculo_solicita', 'fecha', 'hora_salida', 'hora_llegada', 'destino', 'tarea']
        widgets = {
            'fecha': forms.DateInput(attrs={'type': 'date'}),
            'hora_salida': forms.TimeInput(attrs={'type': 'time'}),
            'hora_llegada': forms.TimeInput(attrs={'type': 'time'}),
        }
    
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # Default: Show only available vehicles
        queryset = Vehiculo.objects.filter(estado='DISPONIBLE')
        
        # User requested to show ALL available vehicles regardless of area
        # We process 'user' argument to keep signature but do not filter by it.
        if user:
            print(f"DEBUG FORM: User {user.nombre} accessing form. Showing all DISPONIBLE vehicles.")

        self.fields['vehiculo_solicita'].queryset = queryset
        
        # Add basic styling class to all fields
        for field in self.fields:
            self.fields[field].widget.attrs['class'] = 'form-control'

from .models import Registro

class RegistroSalidaForm(forms.ModelForm):
    class Meta:
        model = Registro
        fields = ['kilometraje', 'imagen_panel']
        widgets = {
            'kilometraje': forms.NumberInput(attrs={'min': '0'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields:
            self.fields[field].widget.attrs['class'] = 'form-control'
        # Make image optional for simulation
        self.fields['imagen_panel'].required = False
        # Kilometraje is set automatically from vehicle's current odometer
        self.fields['kilometraje'].required = False
        self.fields['kilometraje'].initial = 0

from django.utils import timezone

class ReporteUsoForm(forms.Form):
    MESES = [
        ('', 'Todos'),
        ('1', 'Enero'), ('2', 'Febrero'), ('3', 'Marzo'), ('4', 'Abril'),
        ('5', 'Mayo'), ('6', 'Junio'), ('7', 'Julio'), ('8', 'Agosto'),
        ('9', 'Septiembre'), ('10', 'Octubre'), ('11', 'Noviembre'), ('12', 'Diciembre')
    ]
    
    area = forms.ChoiceField(choices=[], required=False, label="Area")
    vehiculo = forms.ModelChoiceField(queryset=Vehiculo.objects.all(), required=False, empty_label="Todos", label="Vehículo")
    mes = forms.ChoiceField(choices=MESES, required=False, label="Mes")
    anio = forms.ChoiceField(choices=[], required=False, label="Año")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Add 'Todas' option to department choices
        departamento_choices = [('all', 'Todas')] + list(Vehiculo.departamento_choices)
        self.fields['area'].choices = departamento_choices
        
        # Populate Year choices based on Solicitud dates
        # Get unique years from Solicitud dates
        years = Solicitud.objects.dates('fecha', 'year').values_list('fecha__year', flat=True).distinct()
        years_list = list(years)
        
        # Ensure current year is in the list even if no requests yet
        current_year = timezone.now().year
        if current_year not in years_list:
            years_list.append(current_year)
            
        years_list.sort(reverse=True)
        
        year_choices = [('', 'Todos')] + [(str(y), str(y)) for y in years_list]
        self.fields['anio'].choices = year_choices
        
        # Add styling
        for field in self.fields:
            self.fields[field].widget.attrs['class'] = 'form-control'
            self.fields[field].widget.attrs['style'] = 'padding: 8px; border-radius: 4px; border: 1px solid #ddd;'
        
        # Specific width for year
        # self.fields['anio'].widget.attrs['style'] += ' width: 100px;' # ChoiceField doesn't need width restriction as strictly


from .models import ChecklistSolicitud

class ChecklistForm(forms.ModelForm):
    class Meta:
        model = ChecklistSolicitud
        fields = ['luces_ok', 'frenos_ok', 'neumaticos_ok', 'motor_ok', 'carroceria_ok', 'observaciones']
        labels = {
            'luces_ok': 'Luces en buen estado',
            'frenos_ok': 'Frenos funcionando correctamente',
            'neumaticos_ok': 'Neumáticos en buen estado',
            'motor_ok': 'Motor sin anomalías',
            'carroceria_ok': 'Carrocería sin daños visibles',
            'observaciones': 'Observaciones (opcional)',
        }
        widgets = {
            'observaciones': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Describa cualquier anomalía encontrada...'}),
        }


# ─── Formularios del módulo Relleno ───────────────────────────────────────────

from .models import Empresa, VehiculoRelleno, Producto, RegistroRelleno


class EmpresaForm(forms.ModelForm):
    class Meta:
        model = Empresa
        fields = ['nombre_razon', 'razon_social', 'rut', 'giro', 'direccion', 'region', 'ciudad', 'pais', 'fono']
        widgets = {
            'rut': forms.TextInput(attrs={
                'id': 'id_empresa_rut',
                'maxlength': '18',
                'placeholder': 'Ej: 76.123.456-7',
                'autocomplete': 'off',
            })
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'

    def clean_rut(self):
        """Normaliza el RUT: quita puntos, agrega formato XX.XXX.XXX-X."""
        rut = self.cleaned_data.get('rut', '').strip()
        # Elimina puntos y espacios, convierte a mayúsculas
        rut = rut.replace('.', '').replace(' ', '').upper()
        if len(rut) < 2 or len(rut) > 18:
            raise forms.ValidationError("RUT inválido (máximo 18 caracteres).")
        if '-' not in rut:
            raise forms.ValidationError("RUT inválido. Debe incluir guion (ej: 76123456-7).")
        partes = rut.split('-', 1)
        cuerpo, dv = partes[0], partes[1]
        if not cuerpo.isdigit():
            raise forms.ValidationError("La parte numérica del RUT solo debe contener dígitos.")
        # Formatear cuerpo con puntos cada 3 dígitos desde la derecha
        cuerpo_fmt = ''
        for i, ch in enumerate(reversed(cuerpo)):
            if i > 0 and i % 3 == 0:
                cuerpo_fmt = '.' + cuerpo_fmt
            cuerpo_fmt = ch + cuerpo_fmt
        return f"{cuerpo_fmt}-{dv}"


class VehiculoRellenoForm(forms.ModelForm):
    class Meta:
        model = VehiculoRelleno
        fields = ['patente', 'patente_acople', 'tipo_camion', 'largo', 'tamanio', 'numero_ejes', 'estado']
        widgets = {
            'largo': forms.NumberInput(attrs={'step': '0.01', 'min': '0'}),
            'numero_ejes': forms.NumberInput(attrs={'min': '1'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'


class ProductoForm(forms.ModelForm):
    class Meta:
        model = Producto
        fields = ['tipo', 'descripcion']
        widgets = {
            'descripcion': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'


class RegistroRellenoForm(forms.ModelForm):
    class Meta:
        model = RegistroRelleno
        fields = ['vehiculo', 'empresa', 'producto', 'pesaje', 'tipo_movimiento', 'fecha_hora']
        widgets = {
            'fecha_hora': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
            'pesaje': forms.NumberInput(attrs={'step': '0.01', 'min': '0'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'
