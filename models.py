from sqlalchemy import Column, Integer, String, DateTime
from database import base
from datetime import datetime, timezone

class URL(base):
    __tablename__="urls"

    id=Column(Integer, primary_key=True, index=True)
    original_url=Column(String, nullable=False)
    short_code=Column(String,unique=True,index=True,nullable=False)
    created =Column(DateTime, default=datetime.now(timezone.utc))
    expires_at = Column(DateTime(timezone=True), nullable=False)