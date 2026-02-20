from abc import ABC, abstractmethod

import httpx
from loguru import logger

from config import KEYWORDS
from models import Article

# 공통 HTTP 헤더
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
}


class BaseAgent(ABC):
    source_name: str = ""
    base_url: str = ""

    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None

    async def get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                headers=DEFAULT_HEADERS,
                follow_redirects=True,
                timeout=30.0,
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    @abstractmethod
    async def fetch_articles(self) -> list[Article]:
        """최신 기사 목록을 수집한다."""

    @abstractmethod
    async def parse(self, html: str) -> list[Article]:
        """HTML을 파싱하여 Article 목록을 반환한다."""

    def is_relevant(self, article: Article) -> bool:
        """M&A / 자본시장 키워드가 제목 또는 요약에 포함되어 있는지 확인한다."""
        text = f"{article.title} {article.summary}".upper()
        for kw in KEYWORDS:
            if kw.upper() in text:
                return True
        return False

    async def run(self) -> list[Article]:
        """기사 수집 → 키워드 필터링까지 수행하고 결과를 반환한다."""
        try:
            articles = await self.fetch_articles()
            relevant = [a for a in articles if self.is_relevant(a)]
            logger.info(
                "[{}] 수집 {}건 → 필터 통과 {}건",
                self.source_name,
                len(articles),
                len(relevant),
            )
            return relevant
        except Exception as e:
            logger.warning("[{}] 크롤링 실패: {}", self.source_name, e)
            return []
