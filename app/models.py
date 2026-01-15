"""Модели данных"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, HttpUrl


class NewsArticle(BaseModel):
    """Модель новостной статьи"""
    title: str
    url: str
    description: Optional[str] = None
    author: Optional[str] = None
    published_at: Optional[datetime] = None
    source: str  # Название источника (например, "habr")
    tags: list[str] = []
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }

