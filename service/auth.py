import os
from datetime import UTC, datetime, timedelta
from secrets import compare_digest
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

username = os.environ["API_USERNAME"]
password = os.environ["API_PASSWORD"]
secret = os.environ["JWT_SECRET"]
if not username or not password or len(secret.encode()) < 32:
    raise ValueError("Задайте логин, пароль и JWT_SECRET длиной от 32 байт")

oauth2 = OAuth2PasswordBearer(tokenUrl="token")


def login(user: str, user_password: str) -> str:
    if not (
        compare_digest(user.encode(), username.encode())
        and compare_digest(user_password.encode(), password.encode())
    ):
        raise HTTPException(
            401, "Неверный логин или пароль", headers={"WWW-Authenticate": "Bearer"}
        )
    expires = datetime.now(UTC) + timedelta(minutes=30)
    return jwt.encode({"sub": username, "exp": expires}, secret, algorithm="HS256")


def check_token(token: Annotated[str, Depends(oauth2)]) -> None:
    try:
        payload = jwt.decode(
            token, secret, algorithms=["HS256"], options={"require": ["exp", "sub"]}
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            401, "Недействительный токен", headers={"WWW-Authenticate": "Bearer"}
        ) from None
    if payload["sub"] != username:
        raise HTTPException(403, "Недостаточно прав")
