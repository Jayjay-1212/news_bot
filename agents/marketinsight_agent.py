from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from loguru import logger

from models import Article
from .base_agent import BaseAgent


class MarketInsightAgent(BaseAgent):
    source_name = "마켓인사이트"
    base_url = "https://www.hankyung.com"

    # 한국경제 마켓인사이트 섹션 URL
    _section_urls = [
        "https://www.hankyung.com/globalmarket",
    ]

    async def fetch_articles(self) -> list[Article]:
        client = await self.get_client()
        all_articles: list[Article] = []

        for url in self._section_urls:
            try:
                resp = await client.get(url)
                resp.raise_for_status()
                articles = await self.parse(resp.text)
                all_articles.extend(articles)
            except Exception as e:
                logger.warning("[마켓인사이트] {} 접근 실패: {}", url, e)

        return all_articles

    async def parse(self, html: str) -> list[Article]:
        soup = BeautifulSoup(html, "lxml")
        articles: list[Article] = []
        seen_urls: set[str] = set()

        # 한경 기사 링크 패턴: /article/숫자(+알파벳)
        pattern = re.compile(r"/article/\d{12}\w*")

        for a_tag in soup.find_all("a", href=pattern):
            href: str = a_tag["href"]
            full_url = urljoin(self.base_url, href)
            if full_url in seen_urls:
                continue
            seen_urls.add(full_url)

            # 제목: <h3>, <strong> 자식 또는 링크 텍스트
            title_tag = a_tag.find(["h3", "h2", "strong", "span"])
            title = title_tag.get_text(strip=True) if title_tag else a_tag.get_text(strip=True)

            # 이미지만 있는 링크인 경우 — 같은 href의 다른 <a>에서 제목 찾기
            if not title or len(title) < 5:
                sibling = soup.find("a", href=href, string=True)
                if sibling and sibling != a_tag:
                    title = sibling.get_text(strip=True)
            if not title or len(title) < 5:
                continue

            # 날짜: 형제/부모 요소에서 시간 패턴 탐색
            published_at = ""
            parent = a_tag.parent
            if parent:
                time_tag = parent.find("time")
                if time_tag:
                    published_at = time_tag.get_text(strip=True)
                else:
                    # "2026.02.19 08:31" 형태 텍스트 탐색
                    text = parent.get_text()
                    date_match = re.search(
                        r"(\d{4}\.\d{2}\.\d{2}\s+\d{2}:\d{2})", text
                    )
                    if date_match:
                        published_at = date_match.group(1)

            # 요약
            summary = ""
            if parent:
                p_tag = parent.find("p")
                if p_tag:
                    summary = p_tag.get_text(strip=True)

            articles.append(
                Article(
                    url=full_url,
                    title=title,
                    source=self.source_name,
                    published_at=published_at,
                    summary=summary,
                )
            )

        logger.debug("[마켓인사이트] 파싱 완료: {}건", len(articles))
        return articles
