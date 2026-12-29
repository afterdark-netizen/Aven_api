import os
import uuid
import secrets
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Generator

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import DateTime, String, create_engine, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

router = APIRouter(prefix="/v1/auth", tags=["authentication"])
bearer = HTTPBearer(auto_error=False)
password_hash = PasswordHash.recommended()
TOKEN_TTL_MINUTES = 30
JWT_ALGORITHM = "HS256"


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: str
    email: EmailStr


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


def _database_url() -> str | None:
    url = os.getenv("DATABASE_URL")
    if url and url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url and url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


@lru_cache(maxsize=1)
def _engine():
    url = _database_url()
    if not url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "DATABASE_NOT_CONFIGURED", "message": "Account storage is not configured yet."},
        )
    return create_engine(url, pool_pre_ping=True)


def get_db() -> Generator[Session, None, None]:
    factory = sessionmaker(bind=_engine(), autoflush=False, autocommit=False)
    with factory() as session:
        yield session


def initialize_database() -> None:
    if _database_url():
        Base.metadata.create_all(bind=_engine())


def _token_secret() -> str:
    secret = os.getenv("AVEN_AUTH_SECRET", "")
    if len(secret) < 32:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "AUTH_SECRET_NOT_CONFIGURED", "message": "Account authentication is not configured yet."},
        )
    return secret


def _issue_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": user.id, "iat": now, "exp": now + timedelta(minutes=TOKEN_TTL_MINUTES)}
    return jwt.encode(payload, _token_secret(), algorithm=JWT_ALGORITHM)


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(status_code=401, detail={"code": "AUTH_REQUIRED", "message": "Sign in to continue."})
    try:
        payload = jwt.decode(credentials.credentials, _token_secret(), algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail={"code": "INVALID_TOKEN", "message": "Your session is invalid or expired."}) from exc
    user = db.get(User, user_id) if user_id else None
    if user is None:
        raise HTTPException(status_code=401, detail={"code": "INVALID_TOKEN", "message": "Your session is no longer valid."})
    return user


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    _token_secret()  # Fail before writing an account if token signing is not configured.
    email = str(payload.email).strip().lower()
    user = User(email=email, password_hash=password_hash.hash(payload.password))
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail={"code": "EMAIL_ALREADY_REGISTERED", "message": "An account with this email already exists."}) from exc
    return TokenResponse(
        access_token=_issue_token(user),
        expires_in=TOKEN_TTL_MINUTES * 60,
        user=UserResponse(id=user.id, email=user.email),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = str(payload.email).strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not password_hash.verify(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail={"code": "INVALID_CREDENTIALS", "message": "Email or password is incorrect."})
    return TokenResponse(
        access_token=_issue_token(user),
        expires_in=TOKEN_TTL_MINUTES * 60,
        user=UserResponse(id=user.id, email=user.email),
    )


class GoogleLoginRequest(BaseModel):
    credential: str = Field(min_length=20, max_length=10000)


@router.get("/google/config")
def google_config():
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    return {"client_id": client_id, "enabled": bool(client_id)}


@router.post("/google", response_model=TokenResponse)
def google_login(payload: GoogleLoginRequest, db: Session = Depends(get_db)):
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    if not client_id:
        raise HTTPException(status_code=503, detail={"code": "GOOGLE_SIGN_IN_NOT_CONFIGURED", "message": "Google sign-in is not configured yet."})
    try:
        from google.auth.transport.requests import Request
        from google.oauth2 import id_token
        claims = id_token.verify_oauth2_token(payload.credential, Request(), client_id)
    except Exception as exc:
        raise HTTPException(status_code=401, detail={"code": "GOOGLE_CREDENTIAL_INVALID", "message": "Google could not verify this sign-in. Please try again."}) from exc
    email = str(claims.get("email", "")).strip().lower()
    if not email or claims.get("email_verified") is not True:
        raise HTTPException(status_code=401, detail={"code": "GOOGLE_EMAIL_UNVERIFIED", "message": "Use a Google account with a verified email address."})
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, password_hash=password_hash.hash(secrets.token_urlsafe(48)))
        db.add(user)
        try:
            db.commit()
            db.refresh(user)
        except IntegrityError as exc:
            db.rollback()
            user = db.scalar(select(User).where(User.email == email))
            if user is None:
                raise HTTPException(status_code=409, detail={"code": "ACCOUNT_CREATE_FAILED", "message": "Could not create your AVEN account. Please try again."}) from exc
    return TokenResponse(access_token=_issue_token(user), expires_in=TOKEN_TTL_MINUTES * 60, user=UserResponse(id=user.id, email=user.email))


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(current_user)):
    return UserResponse(id=user.id, email=user.email)
