import bcrypt
from datetime import datetime, timedelta, timezone
import hmac
from jose import JWTError, jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from sqlalchemy.orm import Session

from database import get_db
from models.models import User
import os

load_dotenv()

JWT_SECRET = os.environ.get("JWT_SECRET", "")
if len(JWT_SECRET.encode()) < 32:
    raise RuntimeError("Set JWT_SECRET to at least 32 random bytes before starting the API.")
STAFF_ROLES = ("HOD", "Proctor")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 8

bearer_scheme = HTTPBearer(auto_error=False)

# ── Password helpers ──────────────────────────────────────────────────────────
def hash_password(password: str) -> str:
    pw_bytes = password.encode("utf-8")
    if len(password.strip()) < 8 or len(pw_bytes) > 72:
        raise HTTPException(422, "Use at least 8 characters and at most 72 UTF-8 bytes.")
    return bcrypt.hashpw(pw_bytes, bcrypt.gensalt()).decode("utf-8")

def verify_password(plain: str, hashed: str) -> bool:
    pw_bytes = plain.encode("utf-8")
    if len(pw_bytes) > 72:
        return False
    try:
        return bcrypt.checkpw(pw_bytes, hashed.encode("utf-8"))
    except ValueError:
        return False

# ── JWT helpers ───────────────────────────────────────────────────────────────
def _password_version(user: User) -> str:
    # Revoke prior tokens after password changes without exposing the bcrypt hash.
    return hmac.digest(JWT_SECRET.encode(), user.password_hash.encode(), "sha256").hex()


def create_access_token(user: User) -> str:
    expire = datetime.now(timezone.utc) + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    payload = {"id": user.user_id, "role": user.role, "exp": expire,
               "pwd_version": _password_version(user)}
    return jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)


def unauthorized():
    return HTTPException(401, "Sign in again.", headers={"WWW-Authenticate": "Bearer"})


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> dict:
    if not credentials:
        raise unauthorized()
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[ALGORITHM],
                             options={"require_exp": True})
    except (JWTError, ValueError, TypeError):
        raise unauthorized() from None
    uid = payload.get("id")
    if type(uid) is not int or payload.get("role") not in STAFF_ROLES:
        raise unauthorized()
    user = db.get(User, uid)
    version = payload.get("pwd_version")
    if (not user or user.role != payload["role"] or not isinstance(version, str)
            or not hmac.compare_digest(version.encode(), _password_version(user).encode())):
        raise unauthorized()
    return {"user_id": user.user_id, "role": user.role}


def require_hod(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] != "HOD":
        raise HTTPException(status_code=403, detail="HOD access only")
    return current_user

def require_proctor(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] != "Proctor":
        raise HTTPException(status_code=403, detail="Proctor access only")
    return current_user


def office_hod_id(db: Session = Depends(get_db)) -> int:
    # Legacy visit rows belong to one installation, with no per-row office field.
    selected = os.getenv("KIOSK_HOD_ID", "").strip()
    if not selected.isascii() or not selected.isdigit() or len(selected) > 10:
        raise HTTPException(503, "Office is not configured.")
    account = db.get(User, int(selected))
    if not account or account.role != "HOD":
        raise HTTPException(503, "Office is not configured.")
    return account.user_id


def require_office_hod(
    user: dict = Depends(require_hod), office_id: int = Depends(office_hod_id)
):
    if user["user_id"] != office_id:
        raise HTTPException(403, "Office access required.")
    return user
