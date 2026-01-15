"""Модуль парсинга новостных сайтов"""

from app.news_parser.habr import get_habr_news, parse_habr_news, parse_habr_articles

__all__ = ['get_habr_news', 'parse_habr_news', 'parse_habr_articles']

