from fastapi import APIRouter, BackgroundTasks
from typing import List

from app.models import NewsArticle
from app.redis_client import get_articles_from_redis, ping_redis
from app.tasks import parse_habr_news_task

router = APIRouter()


@router.get("/health")
async def health_check():
    # TODO доделать проверку бота и celery
    redis_ok = ping_redis()
    return {"API": "ok",
            "redis": redis_ok}


@router.post("/news/parse")
async def parse_news(background_tasks: BackgroundTasks, limit: int = 20):
    """Запуск парсинга новостей в фоне"""
    task = parse_habr_news_task.delay(limit=limit)
    return {
        "status": "started",
        "task_id": task.id,
        "message": "Парсинг новостей запущен"
    }


@router.get("/news", response_model=List[NewsArticle])
async def get_news(limit: int = 50):
    """Получение новостей из Redis"""
    articles = get_articles_from_redis(limit=limit)
    return articles


@router.get("/news/latest", response_model=List[NewsArticle])
async def get_latest_news(limit: int = 10):
    """Получение последних новостей"""
    articles = get_articles_from_redis(limit=limit)
    return articles
