from __future__ import annotations

from urllib.parse import urljoin

from bs4 import BeautifulSoup
from loguru import logger

from models import Article
from .base_agent import BaseAgent


class TheBellAgent(BaseAgent):
    source_name = "더벨"
    base_url = "https://www.thebell.co.kr"

    # 크롤링 대상 페이지 (메인 페이지 — 무료 기사 포함)
    _index_url = "https://www.thebell.co.kr/front/index.asp"

    async def fetch_articles(self) -> list[Article]:
        client = await self.get_client()
        # 세션 쿠키 확보를 위해 메인 페이지 먼저 방문
        resp = await client.get(
            self._index_url,
            headers={"Referer": self.base_url + "/"},
        )
        resp.raise_for_status()
        return await self.parse(resp.text)

    async def parse(self, html: str) -> list[Article]:
        soup = BeautifulSoup(html, "lxml")
        articles: list[Article] = []
        seen_urls: set[str] = set()

        # 더벨 기사 링크 패턴: /front/newsview.asp?code=...&key=...
        for a_tag in soup.find_all("a", href=True):
            href: str = a_tag["href"]
            if "newsview.asp" not in href:
                continue

            full_url = urljoin(self.base_url, href)
            if full_url in seen_urls:
                continue
            seen_urls.add(full_url)

            # 제목: <h3>, <h4>, 또는 링크 텍스트
            title_tag = a_tag.find(["h3", "h4", "strong"])
            title = title_tag.get_text(strip=True) if title_tag else a_tag.get_text(strip=True)
            if not title:
                continue

            # 요약: 부모 요소에서 <em>, <p> 등 탐색
            summary = ""
            parent = a_tag.parent
            if parent:
                em_tag = parent.find("em")
                if em_tag:
                    summary = em_tag.get_text(strip=True)

            articles.append(
                Article(
                    url=full_url,
                    title=title,
                    source=self.source_name,
                    published_at="",  # 메인 페이지에서는 개별 날짜 미제공
                    summary=summary,
                )
            )

        logger.debug("[더벨] 파싱 완료: {}건", len(articles))
        return articles
