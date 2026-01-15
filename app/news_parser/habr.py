"""Парсер новостей с сайта habr.ru"""
import asyncio
from datetime import datetime
from typing import List
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from app.models import NewsArticle

HABR_BASE_URL = "https://habr.com"
HABR_NEWS_URL = f"{HABR_BASE_URL}/ru/news/"
HABR_ARTICLES_URL = f"{HABR_BASE_URL}/ru/articles/"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
    " AppleWebKit/537.36 (KHTML, like Gecko)"
    "Chrome/120.0.0.0 Safari/537.36"
}


async def fetch_page(url: str) -> BeautifulSoup:
    """Получение HTML страницы"""
    async with httpx.AsyncClient(timeout=30.0, headers=HEADERS, follow_redirects=True) as client:
        try:
            response = await client.get(url)
            response.raise_for_status()
            return BeautifulSoup(response.text, "html.parser")
        except httpx.HTTPError as e:
            raise Exception(f"Ошибка при загрузке страницы {url}: {e}")


def parse_article_card(card, base_url: str = HABR_BASE_URL) -> NewsArticle | None:
    """Парсинг карточки статьи"""
    try:
        # Заголовок и ссылка
        title_elem = card.select_one("h2.tm-title a, h3.tm-title a, .tm-title a")
        if not title_elem:
            return None

        title = title_elem.get_text(strip=True)
        relative_url = title_elem.get("href", "")
        if not relative_url:
            return None

        url = urljoin(base_url, relative_url)

        # Описание
        description_elem = card.select_one(
            ".tm-article-snippet__text, .article-formatted-body, .tm-article-body"
        )
        description = (
            description_elem.get_text(strip=True)[:500] if description_elem else None
        )

        # Автор
        author_elem = card.select_one(
            ".tm-user-info__username, .tm-user-info__name, a.tm-user-info__username"
        )
        author = author_elem.get_text(strip=True) if author_elem else None

        # Дата публикации
        time_elem = card.select_one("time, .tm-published-date")
        published_at = None
        if time_elem:
            datetime_attr = time_elem.get("datetime")
            if datetime_attr:
                try:
                    published_at = datetime.fromisoformat(
                        datetime_attr.replace("Z", "+00:00")
                    )
                except (ValueError, AttributeError):
                    pass

        # Теги
        tags = []
        tags_elems = card.select(".tm-publication-hub__link, .tm-tags-list__link")
        for tag_elem in tags_elems:
            tag_text = tag_elem.get_text(strip=True)
            if tag_text:
                tags.append(tag_text)

        return NewsArticle(
            title=title,
            url=url,
            description=description,
            author=author,
            published_at=published_at,
            source="habr",
            tags=tags,
        )
    except Exception as e:
        print(f"Ошибка при парсинге карточки: {e}")
        return None


async def parse_habr_news(limit: int = 20) -> List[NewsArticle]:
    """Парсинг новостей с Habr"""
    soup = await fetch_page(HABR_NEWS_URL)

    articles = []
    # Ищем карточки статей (современная структура Habr)
    article_cards = soup.select(
        "article.tm-articles-list__item, "
        ".tm-articles-list__item, "
        ".article-card, "
        ".tm-article-card"
    )

    # Если не нашли, пробуем альтернативные селекторы
    if not article_cards:
        article_cards = soup.select(
            "[data-article-id], "
            ".content-list__item, "
            ".post"
        )

    for card in article_cards[:limit]:
        article = parse_article_card(card)
        if article:
            articles.append(article)

    return articles


async def parse_habr_articles(limit: int = 20) -> List[NewsArticle]:
    """Парсинг статей с Habr"""
    soup = await fetch_page(HABR_ARTICLES_URL)

    articles = []
    article_cards = soup.select(
        "article.tm-articles-list__item, "
        ".tm-articles-list__item, "
        ".article-card, "
        ".tm-article-card"
    )

    if not article_cards:
        article_cards = soup.select(
            "[data-article-id], "
            ".content-list__item, "
            ".post"
        )

    for card in article_cards[:limit]:
        article = parse_article_card(card)
        if article:
            articles.append(article)

    return articles


def filter_articles_by_keywords(
    articles: List[NewsArticle], keywords: List[str]
) -> List[NewsArticle]:
    """Фильтрация статей по ключевым словам"""
    if not keywords:
        return articles

    filtered = []
    keywords_lower = [kw.lower() for kw in keywords]

    for article in articles:
        # Проверяем заголовок, описание и теги
        text_to_check = " ".join(
            [
                article.title,
                article.description or "",
                " ".join(article.tags),
            ]
        ).lower()

        if any(keyword in text_to_check for keyword in keywords_lower):
            filtered.append(article)

    return filtered


async def get_habr_news(
    keywords: List[str] | None = None, limit: int = 20
) -> List[NewsArticle]:
    """Основная функция для получения новостей с Habr"""
    # Парсим новости и статьи
    news_articles = await parse_habr_news(limit=limit)
    articles = await parse_habr_articles(limit=limit)

    all_articles = news_articles + articles

    # Фильтруем по ключевым словам, если они указаны
    if keywords:
        all_articles = filter_articles_by_keywords(all_articles, keywords)

    return all_articles


async def main():
    """Тестовая функция"""
    from app.config import settings

    articles = await get_habr_news(keywords=settings.keywords_list, limit=10)

    print(f"Найдено статей: {len(articles)}")
    for article in articles:
        print(f"\n{article.title}")
        print(f"URL: {article.url}")
        print(f"Автор: {article.author}")
        print(f"Теги: {', '.join(article.tags)}")


if __name__ == "__main__":
    asyncio.run(main())
