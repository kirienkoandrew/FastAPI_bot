import json
from datetime import datetime
from typing import List

from redis import Redis
from redis.exceptions import RedisError

from app.config import settings  # достаем настройки redis из конфига
from app.models import NewsArticle


def get_redis_client() -> Redis:
    """Создаем redis клиента"""
    client = Redis.from_url(settings.redis_url, decode_responses=True)
    return client


def ping_redis() -> bool:
    """Тест redis"""
    try:
        client = get_redis_client()
        result = client.ping()
        return bool(result)
    except RedisError as e:
        return False


def get_articles_from_redis(key_prefix: str = "habr:articles", limit: int = 50) -> List[NewsArticle]:
    """Получение статей из Redis"""
    redis_client = get_redis_client()
    articles = []
    
    # Ищем все ключи с префиксом
    pattern = f"{key_prefix}:*"
    keys = redis_client.keys(pattern)
    
    # Ограничиваем количество
    keys = keys[:limit]
    
    for key in keys:
        try:
            article_json = redis_client.get(key)
            if article_json:
                article_dict = json.loads(article_json)
                article = NewsArticle(**article_dict)
                articles.append(article)
        except Exception as e:
            print(f"Ошибка при загрузке статьи из Redis {key}: {e}")
            continue
    
    # Сортируем по дате публикации (новые первыми)
    articles.sort(key=lambda x: x.published_at or datetime.min, reverse=True)
    
    return articles
