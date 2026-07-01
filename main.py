from fastapi import FastAPI, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone
from fastapi.middleware.cors import CORSMiddleware
from database import SessionLocal, engine, base
import models
from models import URL
from redis_client import redis_client
from config import settings
from utilis import generate_short_code

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://localhost:8000",
    "https://127.0.0.1:8000/"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# create tables
models.base.metadata.create_all(bind=engine)


# ---------------- DB SESSION ----------------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------- HOME ----------------
@app.get("/")
def home():
    return {"message": "URL Shortener API is running 🚀"}


# ---------------- CREATE SHORT URL ----------------
@app.post("/shorten")
def create_short_url(original_url: str, db: Session = Depends(get_db)):

    # check existing
    existing_url = db.query(URL).filter(URL.original_url == original_url).first()
    if existing_url:
        return {
            "short_url": f"/r/{existing_url.short_code}",
            "original_url": existing_url.original_url,
            "expires_at": existing_url.expires_at
        }

    # generate unique short code
    short_code = generate_short_code()
    while db.query(URL).filter(URL.short_code == short_code).first():
        short_code = generate_short_code()

    # expiration time (UTC aware)
    expires_minutes = int(settings.EXPIRE_MINUTES)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)

    # save to DB
    new_url = URL(
        original_url=original_url,
        short_code=short_code,
        expires_at=expires_at
    )

    db.add(new_url)
    db.commit()
    db.refresh(new_url)

    # store in Redis (IMPORTANT: must be BEFORE return logic)
    redis_client.set(short_code, original_url, ex=expires_minutes * 60)

    return {
        "message": "Short URL created successfully",
        "short_url": f"/r/{short_code}",
        "original_url": original_url,
        "expires_at": expires_at
    }


# ---------------- REDIRECT ----------------
@app.get("/r/{short_code}")
def redirect_url(short_code: str, db: Session = Depends(get_db)):

    # Redis check
    cached_url = redis_client.get(short_code)
    if cached_url:
        if isinstance(cached_url, bytes):
            cached_url = cached_url.decode("utf-8")
        return RedirectResponse(cached_url)

    # DB check
    url = db.query(URL).filter(URL.short_code == short_code).first()
    if not url:
        raise HTTPException(status_code=404, detail="URL not found")

    # expiry check
    db_time = url.expires_at
    if db_time.tzinfo is None:
        db_time = db_time.replace(tzinfo=timezone.utc)

    now = datetime.now(timezone.utc)

    if db_time < now:
        raise HTTPException(status_code=410, detail="URL expired")

    # cache again
    ttl = int((db_time - now).total_seconds())
    if ttl > 0:
        redis_client.set(short_code, url.original_url, ex=ttl)

    return RedirectResponse(url.original_url)


# ---------------- GET ALL URLS ----------------
@app.get("/urls")
def get_all_urls(db: Session = Depends(get_db)):
    return db.query(URL).all()