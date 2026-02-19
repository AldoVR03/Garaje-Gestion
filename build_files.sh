echo "BUILD START"


# Create and activate virtual environment
python3.12 -m venv .venv_build
source .venv_build/bin/activate

# Install dependencies
python -m pip install -r requirements.txt

# Run collectstatic
python manage.py collectstatic --noinput --clear

echo "BUILD END"
