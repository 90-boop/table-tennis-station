import os
from sqlalchemy import select
from .database import SessionLocal
from .models import User
from .security import hash_password

name = os.getenv("ADMIN_NAME", "Station Administrator")
email = os.getenv("ADMIN_EMAIL", "admin@example.com").lower().strip()
password = os.getenv("ADMIN_PASSWORD")
if not password or len(password) < 12:
    raise SystemExit("Set ADMIN_PASSWORD to a private password with at least 12 characters.")
db = SessionLocal()
try:
    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        existing.role = "admin"
        existing.full_name = name
        existing.password_hash = hash_password(password)
        print("Existing account updated as administrator.")
    else:
        db.add(User(full_name=name, email=email, password_hash=hash_password(password), role="admin"))
        print("Administrator account created.")
    db.commit()
finally:
    db.close()
