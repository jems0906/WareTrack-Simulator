from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from .models import Base, User
from .security import hash_password, is_hashed_password

SQLALCHEMY_DATABASE_URL = "sqlite:///./wms.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)


def seed_default_users():
	db = SessionLocal()
	try:
		default_users = [
			{"username": "admin", "password": "admin123", "role": "admin"},
			{"username": "receiver", "password": "receiver123", "role": "receiver"},
			{"username": "picker", "password": "picker123", "role": "picker"},
			{"username": "shipper", "password": "shipper123", "role": "shipper"},
		]
		for item in default_users:
			existing = db.query(User).filter_by(username=item["username"]).first()
			if not existing:
				db.add(User(username=item["username"], password=hash_password(item["password"]), role=item["role"]))
			else:
				# Upgrade legacy plaintext passwords to hashed values.
				if not is_hashed_password(existing.password):
					existing.password = hash_password(item["password"])
				if existing.role != item["role"]:
					existing.role = item["role"]
		db.commit()
	finally:
		db.close()
