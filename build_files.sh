echo "BUILD START"


# Install dependencies into system python (ephemeral container)
python3.12 -m pip install -r requirements.txt --break-system-packages

# Apply migrations
python3.12 manage.py migrate --noinput

python3.12 manage.py collectstatic --noinput --clear

echo "BUILD END"
