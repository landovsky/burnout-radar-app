import base64
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse, HTMLResponse
from sqlalchemy import select

from my_period.config import (
    FITBIT_CLIENT_ID,
    FITBIT_CLIENT_SECRET,
    FITBIT_REDIRECT_URL,
    FITBIT_AUTH_URL,
    FITBIT_TOKEN_URL,
    FITBIT_SCOPES,
)
from my_period.db import engine, tokens, init_db

app = FastAPI(title="my-period")


@app.on_event("startup")
def startup():
    init_db()


@app.get("/")
def index():
    with engine.connect() as conn:
        row = conn.execute(select(tokens).where(tokens.c.provider == "fitbit")).first()
    if row:
        return HTMLResponse("<h3>Fitbit connected ✓</h3><p><a href='/auth/login'>Re-authorize</a></p>")
    return HTMLResponse("<h3>my-period</h3><p><a href='/auth/login'>Connect Fitbit</a></p>")


@app.get("/auth/login")
def auth_login():
    params = urlencode({
        "response_type": "code",
        "client_id": FITBIT_CLIENT_ID,
        "redirect_uri": FITBIT_REDIRECT_URL,
        "scope": FITBIT_SCOPES,
    })
    return RedirectResponse(f"{FITBIT_AUTH_URL}?{params}")


@app.get("/auth/callback")
async def auth_callback(code: str):
    basic = base64.b64encode(f"{FITBIT_CLIENT_ID}:{FITBIT_CLIENT_SECRET}".encode()).decode()

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            FITBIT_TOKEN_URL,
            headers={
                "Authorization": f"Basic {basic}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": FITBIT_REDIRECT_URL,
            },
        )
        resp.raise_for_status()
        data = resp.json()

    expires_at = datetime.now(timezone.utc) + timedelta(seconds=data["expires_in"])

    with engine.begin() as conn:
        existing = conn.execute(select(tokens).where(tokens.c.provider == "fitbit")).first()
        if existing:
            conn.execute(
                tokens.update()
                .where(tokens.c.provider == "fitbit")
                .values(
                    access_token=data["access_token"],
                    refresh_token=data["refresh_token"],
                    expires_at=expires_at,
                )
            )
        else:
            conn.execute(
                tokens.insert().values(
                    provider="fitbit",
                    access_token=data["access_token"],
                    refresh_token=data["refresh_token"],
                    expires_at=expires_at,
                )
            )

    return HTMLResponse("<h3>Fitbit connected ✓</h3><p>You can close this window.</p>")
