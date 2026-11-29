import os
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from models.admin import Admin
from database.session import get_db

load_dotenv()
# Clave secreta con la que se firman los tokens. Se define como variable de entorno
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("Falta la variable de entorno SECRET_KEY")

ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = 8

# Lee el encabezado "Authorization: Bearer <token>"
bearer_scheme = HTTPBearer(auto_error=False)

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

# Authentication functions 

# Hash password
def hash_password(password:str) -> str:
    """It returns the password hashed using argon2 algorithm."""
    return pwd_context.hash(password)

# Authenticate user

def authenticate_user(username: str, password: str, db: Session):
    """It returns the user if the username and password are correct, otherwise it returns None."""
    user = db.query(Admin).filter_by(username=username).first()
    if not user or not pwd_context.verify(password, user.hashed_password):
        return None
    return user

# Create the access token (JWT)
def create_access_token(username: str) -> str:
    """It returns a signed token that expires after TOKEN_EXPIRE_HOURS hours."""
    expires = datetime.now(timezone.utc) + timedelta(hours=TOKEN_EXPIRE_HOURS)
    return jwt.encode({"sub": username, "exp": expires}, SECRET_KEY, algorithm=ALGORITHM)

# Dependency for protected endpoints
def get_current_admin(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Admin:
    """It returns the logged in admin, or answers 401 if the token is missing, invalid or expired."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not credentials:
        raise unauthorized
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise unauthorized
    # The admin must still exist in the database
    admin = db.query(Admin).filter_by(username=payload.get("sub")).first()
    if not admin:
        raise unauthorized
    return admin
