import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL=os.getenv("DATABASE_URL")
EXPIRE_MINUTES=int(os.getenv("EXPIRE_MINUTES"))

class Settings:
    DATABASE_URL: str = DATABASE_URL
    EXPIRE_MINUTES: int = EXPIRE_MINUTES

settings = Settings()