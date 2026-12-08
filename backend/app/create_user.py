"""Create or promote a staff account from the local command line.

Run from backend with its .venv active:
  python -m app.create_user --name "Support Staff" --email staff@example.com --role counsellor
The password is prompted securely and is never accepted as a command-line argument.
"""
import argparse
from getpass import getpass
from sqlalchemy import select
from .database import Base, engine, SessionLocal
from .models import User
from .security import hash_password

ROLES = {"counsellor", "district", "state", "national", "national_admin", "admin"}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--role", required=True, choices=sorted(ROLES))
    args = parser.parse_args()
    password = getpass("Set a password (12-128 characters): ")
    confirm = getpass("Confirm password: ")
    if len(password) < 12 or len(password) > 128:
        raise SystemExit("Password must be 12-128 characters.")
    if password != confirm:
        raise SystemExit("Passwords do not match.")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        email = args.email.strip().lower()
        user = db.scalar(select(User).where(User.email == email))
        if user:
            user.role = args.role
            user.full_name = args.name.strip()
            user.password_hash = hash_password(password)
            user.is_active = True
        else:
            user = User(full_name=args.name.strip(), email=email,
                        password_hash=hash_password(password), role=args.role,
                        consent_given=True)
            db.add(user)
        db.commit()
        print(f"Account ready: {email} ({args.role}). No password was printed.")
    finally:
        db.close()

if __name__ == "__main__":
    main()
