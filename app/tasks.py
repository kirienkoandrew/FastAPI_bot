import asyncio
import json
from datetime import datetime
from typing import List

from celery import Celery

from app.config import settings
from app.models import NewsArticle
from app.news_parser.habr import get_habr_news
from app.redis_client import get_redis_client


celery_app = Celery(
    settings.project_name,
    broker=settings.redis_url,
    backend=settings.redis_url,
)


celery_app.conf.update(
    timezone='UTC',
    enable_utc=True,
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    broker_connect_retry_on_startup=True,
    result_expires=3600,
    task_default_queue='newsbot',
    # Настройка периодических задач (Celery Beat)
    beat_schedule={
        'parse-habr-news-every-hour': {
            'task': 'app.tasks.parse_habr_news',
            'schedule': 3600.0,  # Каждый час
            'args': (20,)  # limit=20
        },
    },
)


@celery_app.task(name='app.tasks.ping')
def ping() -> str:
    return "pong"


def _save_articles_to_redis(articles: List[NewsArticle], key_prefix: str = "habr:articles") -> int:
    """Сохранение статей в Redis"""
    redis_client = get_redis_client()
    saved_count = 0
    
    for article in articles:
        # Используем URL как уникальный ключ
        article_key = f"{key_prefix}:{article.url}"
        
        # Проверяем, не сохраняли ли мы уже эту статью
        if not redis_client.exists(article_key):
            # Сохраняем статью как JSON
            article_dict = article.model_dump(mode='json')
            redis_client.setex(
                article_key,
                86400 * 7,  # Храним 7 дней
                json.dumps(article_dict, default=str)
            )
            saved_count += 1
    
    return saved_count


def _get_new_articles(articles: List[NewsArticle], key_prefix: str = "habr:articles") -> List[NewsArticle]:
    """Получение только новых статей (которых нет в Redis)"""
    redis_client = get_redis_client()
    new_articles = []
    
    for article in articles:
        article_key = f"{key_prefix}:{article.url}"
        if not redis_client.exists(article_key):
            new_articles.append(article)
    
    return new_articles


@celery_app.task(name='app.tasks.parse_habr_news')
def parse_habr_news_task(limit: int = 20) -> dict:
    """Celery задача для парсинга новостей с Habr"""
    try:
        # Запускаем async функцию в синхронном контексте
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        articles = loop.run_until_complete(
            get_habr_news(keywords=settings.keywords_list, limit=limit)
        )
        
        loop.close()
        
        # Получаем только новые статьи
        new_articles = _get_new_articles(articles)
        
        # Сохраняем новые статьи в Redis
        saved_count = _save_articles_to_redis(new_articles)
        
        return {
            "status": "success",
            "total_found": len(articles),
            "new_articles": len(new_articles),
            "saved": saved_count,
            "articles": [article.model_dump(mode='json') for article in new_articles[:10]]  # Возвращаем первые 10
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }