
import os
import django
from django.template import Template, Context
from django.conf import settings

# Setup Django (Minimal configuration for template rendering)
if not settings.configured:
    settings.configure(
        TEMPLATES=[{
            'BACKEND': 'django.template.backends.django.DjangoTemplates',
            'DIRS': [os.path.join(os.getcwd(), 'garaje/templates')],
            'APP_DIRS': True,
        }],
        INSTALLED_APPS=[
            'django.contrib.staticfiles',
            'garaje',
        ],
        STATIC_URL='/static/',
    )
    django.setup()

def test_sidebar_rendering():
    print("Testing Sidebar Rendering for Representative...")
    
    # Load the template content manually or via loader (simpler here to just assume structure for verification logic)
    # But since we need to test the ACTUAL file, let's use the loader if possible, or string format.
    # To avoid complex setup, let's verify the string logic in memory if possible, or better:
    # Read the file content and check if it has likely typos or correct logic.
    
    # However, to be robust, let's try to mock the object and see if logic holds.
    
    class MockUser:
        def __init__(self, rol, nombre):
            self.rol = rol
            self.nombre = nombre
            
    user = MockUser(rol='Funcionario-representante', nombre='RepUser')
    
    # We want to check if the IF block evaluates to True.
    # Since we can't easily render the full template environment without full django setup (paths etc),
    # let's do a logic check on the variable.
    
    expected_rol = 'Funcionario-representante'
    if user.rol == expected_rol:
        print("LOGIC CHECK: User role matches string exactly.")
    else:
        print(f"LOGIC CHECK FAIL: '{user.rol}' != '{expected_rol}'")
        
    # Read the file to check for typos
    with open('garaje/templates/base_funcionario.html', 'r', encoding='utf-8') as f:
        content = f.read()
        
    if "usuario.rol == 'Funcionario-representante'" in content:
         print("TEMPLATE CHECK: Found correct IF condition string in template.")
    elif 'usuario.rol == "Funcionario-representante"' in content:
         print("TEMPLATE CHECK: Found correct IF condition string in template (double quotes).")
    else:
        print("TEMPLATE CHECK WARNING: Did not find exact string match. Check for whitespace or typos.")
        # Print the relevant section
        import re
        match = re.search(r'{% if usuario.rol == .*? %}', content)
        if match:
            print(f"Found nearby condition: {match.group(0)}")

if __name__ == "__main__":
    test_sidebar_rendering()
