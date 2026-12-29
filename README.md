# Youth Voice 2027 (student prototype)
    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    python create_admin.py
    python app.py

Website: http://127.0.0.1:5000  |  Admin: http://127.0.0.1:5000/admin
Database: instance/youth.db (created automatically). Internet is needed for Bootstrap and Chart.js.
Before public hosting: turn off debug, set SECRET_KEY, use HTTPS and get approval.
