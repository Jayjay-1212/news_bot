from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from loguru import logger

from models import Article
from .base_agent import BaseAgent


class InvestChosunAgent(BaseAgent):
    source_name = "인베스트조선"
    base_url = "https://www.investchosun.com"

    async def fetch_articles(self) -> list[Article]:
        client = await self.get_client()
        resp = await client.get(self.base_url)
        resp.raise_for_status()
        return await self.parse(resp.text)

    async def parse(self, html: str) -> list[Article]:
        soup = BeautifulSoup(html, "lxml")
        articles: list[Article] = []
        seen_urls: set[str] = set()

        # 인베스트조선 기사 링크 패턴: /site/data/html_dir/YYYY/MM/DD/ID.html
        pattern = re.compile(r"/site/data/html_dir/\d{4}/\d{2}/\d{2}/\d+\.html")

        for a_tag in soup.find_all("a", href=pattern):
            href: str = a_tag["href"]
            full_url = urljoin(self.base_url, href)
            if full_url in seen_urls:
                continue
            seen_urls.add(full_url)

            # 제목: 링크 텍스트 또는 자식 요소 텍스트
            title = a_tag.get_text(strip=True)

            # 이미지만 있는 링크인 경우 — 같은 href를 가진 다른 <a>에서 제목 찾기
            if not title or len(title) < 5:
                sibling = soup.find("a", href=href, string=True)
                if sibling and sibling != a_tag:
                    title = sibling.get_text(strip=True)
            if not title or len(title) < 5:
                continue

            # 날짜: href에서 추출 (YYYY/MM/DD)
            date_match = re.search(r"(\d{4})/(\d{2})/(\d{2})", href)
            published_at = ""
            if date_match:
                published_at = f"{date_match.group(1)}-{date_match.group(2)}-{date_match.group(3)}"

            # 요약: 부모 요소의 <p> 또는 형제 텍스트
            summary = ""
            parent = a_tag.parent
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

        logger.debug("[인베스트조선] 파싱 완료: {}건", len(articles))
        return articles
