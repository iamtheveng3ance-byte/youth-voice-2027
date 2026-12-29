from getpass import getpass
from werkzeug.security import generate_password_hash
from app import run_query

username = input("Admin username: ").strip()
password = getpass("Password (kam az kam 10 characters): ")

if not username or len(password) < 10:
    print("Username likhein aur password kam az kam 10 characters ka rakhein.")
elif run_query("SELECT 1 FROM admin_users WHERE username = ?", (username,)):
    print("Ye username pehle se mojood hai.")
else:
    run_query("INSERT INTO admin_users (username, password_hash) VALUES (?, ?)",
              (username, generate_password_hash(password)))
    print("Admin ban gaya.")
