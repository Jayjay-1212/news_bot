"""
Notion 저장 파이프라인
1. 기사 URL로 본문 fetch
2. Notion DB 없으면 자동 생성
3. 제목 / URL / 출처 / 저장일시 + 기사 원문 블록으로 저장
"""

from __future__ import annotations

import asyncio
import os
from datetime import date

import httpx
from bs4 import BeautifulSoup
from loguru import logger
from notion_client import Client

from config import NOTION_DATABASE_ID, NOTION_PARENT_PAGE_ID, NOTION_TOKEN

_RICH_TEXT_LIMIT = 2000
_CHILDREN_LIMIT = 100
_DB_CACHE_FILE = ".notion_db_id"

_DB_PROPERTIES = {
    "Title": {"title": {}},
    "URL": {"url": {}},
    "출처": {"select": {}},
    "저장일시": {"date": {}},
}


# ── 텍스트 유틸 ───────────────────────────────────────────

def _split_text(text: str, limit: int = _RICH_TEXT_LIMIT) -> list[str]:
    if not text:
        return [""]
    return [text[i : i + limit] for i in range(0, len(text), limit)]


def _rich_text_blocks(text: str) -> list[dict]:
    return [{"type": "text", "text": {"content": chunk}} for chunk in _split_text(text)]


# ── Notion DB 자동 생성 ──────────────────────────────────

def _get_database_id() -> str:
    """
    우선순위:
    1. .env의 NOTION_DATABASE_ID
    2. .notion_db_id 캐시 파일
    3. NOTION_PARENT_PAGE_ID로 자동 생성 후 캐시
    """
    if NOTION_DATABASE_ID:
        return NOTION_DATABASE_ID

    if os.path.exists(_DB_CACHE_FILE):
        cached = open(_DB_CACHE_FILE).read().strip()
        if cached:
            return cached

    if not NOTION_PARENT_PAGE_ID:
        raise ValueError(
            "Notion DB를 찾을 수 없습니다. "
            ".env에 NOTION_DATABASE_ID 또는 NOTION_PARENT_PAGE_ID를 설정하세요."
        )

    client = Client(auth=NOTION_TOKEN)
    db = client.databases.create(
        parent={"type": "page_id", "page_id": NOTION_PARENT_PAGE_ID},
        title=[{"type": "text", "text": {"content": "뉴스 저장함"}}],
        properties=_DB_PROPERTIES,
    )
    db_id = db["id"]
    with open(_DB_CACHE_FILE, "w") as f:
        f.write(db_id)
    logger.info("Notion 데이터베이스 자동 생성 완료: {}", db_id)
    return db_id


# ── 기사 본문 fetch ───────────────────────────────────────

def _fetch_article_body(url: str) -> str:
    """기사 URL에서 본문 텍스트 추출. 실패 시 빈 문자열 반환."""
    try:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        }
        with httpx.Client(headers=headers, timeout=15, follow_redirects=True) as client:
            resp = client.get(url)
            resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "lxml")
        for tag in soup(["script", "style", "nav", "header", "footer", "aside"]):
            tag.decompose()

        for selector in [
            "article",
            "[class*='article-body']",
            "[class*='article_body']",
            "[class*='content-body']",
            "[class*='news-body']",
            "main",
        ]:
            el = soup.select_one(selector)
            if el:
                text = el.get_text(separator="\n", strip=True)
                if len(text) > 200:
                    return text

        body = soup.find("body")
        return body.get_text(separator="\n", strip=True) if body else ""

    except Exception as e:
        logger.warning("기사 본문 fetch 실패 ({}): {}", url, e)
        return ""


# ── Notion 저장 ───────────────────────────────────────────

def _paragraph(text: str) -> dict:
    return {
        "object": "block",
        "type": "paragraph",
        "paragraph": {"rich_text": [{"type": "text", "text": {"content": text}}]},
    }


def _save_to_notion(title: str, url: str, source: str, body: str) -> str:
    """Notion DB에 페이지 생성 후 URL 반환.
    Title property만 사용 — 나머지 메타데이터는 본문 상단 블록으로 삽입.
    """
    client = Client(auth=NOTION_TOKEN)
    db_id = _get_database_id()

    properties = {
        "title": {"title": _rich_text_blocks(title)},
    }

    # 메타데이터 블록 (상단)
    today = date.today().isoformat()
    children: list[dict] = [
        _paragraph(f"출처: {source}"),
        _paragraph(f"URL: {url}"),
        _paragraph(f"저장일시: {today}"),
        _paragraph("─" * 40),
    ]

    # 기사 본문 블록
    if body:
        for chunk in _split_text(body):
            children.append(_paragraph(chunk))

    page = client.pages.create(
        parent={"database_id": db_id},
        properties=properties,
        children=children[:_CHILDREN_LIMIT],
    )

    page_id = page["id"].replace("-", "")
    return f"https://notion.so/{page_id}"


# ── 메인 진입점 ───────────────────────────────────────────

async def save_article_to_notion(title: str, url: str, source: str) -> str:
    body = await asyncio.to_thread(_fetch_article_body, url)
    page_url = await asyncio.to_thread(_save_to_notion, title, url, source, body)
    return page_url
