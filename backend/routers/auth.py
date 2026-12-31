import hmac
import os
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from auth import STAFF_ROLES, create_access_token, hash_password, verify_password
from database import get_db
from limits import public_limit
from models.models import User, HODAvailability, HODInfo

router = APIRouter(prefix="/api/auth", tags=["Auth"], dependencies=[Depends(public_limit)])


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr = Field(max_length=100)
    password: SecretStr
    role: Literal["HOD", "Proctor"]
    enrollment_code: SecretStr


class LoginRequest(BaseModel):
    email: str = Field(min_length=1, max_length=100)
    password: SecretStr


@router.post("/signup", status_code=201)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    hod_code = os.getenv("HOD_ENROLLMENT_CODE", "").strip()
    proctor_code = os.getenv("PROCTOR_ENROLLMENT_CODE", "").strip()
    expected = hod_code if payload.role == "HOD" else proctor_code
    supplied = payload.enrollment_code.get_secret_value().strip()
    if (not expected or hod_code == proctor_code or
            not hmac.compare_digest(expected.encode(), supplied.encode())):
        raise HTTPException(403, "Staff enrollment is unavailable or the code is incorrect.")
    department = os.getenv("HOD_DEPARTMENT", "").strip()
    if payload.role == "HOD" and not 1 <= len(department) <= 50:
        raise HTTPException(503, "HOD department is not configured.")
    if not payload.name.strip():
        raise HTTPException(422, "Enter a name.")
    user = User(
        name=payload.name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password.get_secret_value()),
        role=payload.role,
    )
    if user.role == "HOD":
        user.hod_info = HODInfo(department=department)
        user.hod_availability = HODAvailability(
            is_available=False, status_message="HOD status not yet updated."
        )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Account could not be registered.") from None
    return {"message": "User registered successfully!", "userId": user.user_id, "role": user.role}


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.strip()).first()
    if (not user or user.role not in STAFF_ROLES or
            not verify_password(payload.password.get_secret_value(), user.password_hash)):
        raise HTTPException(401, "Invalid email or password.")
    return {
        "message": "Login successful.",
        "accessToken": create_access_token(user),
        "user": {"id": user.user_id, "name": user.name, "email": user.email, "role": user.role},
    }
