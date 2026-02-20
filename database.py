import aiosqlite
from loguru import logger

from config import DB_PATH
from models import Article

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS sent_articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT UNIQUE NOT NULL,
    title TEXT,
    source TEXT,
    sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    telegram_message_id INTEGER
);
"""


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(_CREATE_TABLE)
        # 기존 DB에 telegram_message_id 컬럼 없으면 추가 (마이그레이션)
        cursor = await db.execute("PRAGMA table_info(sent_articles)")
        columns = [row[1] for row in await cursor.fetchall()]
        if "telegram_message_id" not in columns:
            await db.execute(
                "ALTER TABLE sent_articles ADD COLUMN telegram_message_id INTEGER"
            )
            logger.info("마이그레이션: telegram_message_id 컬럼 추가")
        await db.commit()
    logger.info("데이터베이스 초기화 완료: {}", DB_PATH)


async def is_already_sent(url: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT 1 FROM sent_articles WHERE url = ?", (url,)
        )
        return await cursor.fetchone() is not None


async def mark_as_sent(article: Article, telegram_message_id: int | None = None) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO sent_articles (url, title, source, telegram_message_id) VALUES (?, ?, ?, ?)",
            (article.url, article.title, article.source, telegram_message_id),
        )
        await db.commit()


async def get_article_by_message_id(message_id: int) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT url, title, source FROM sent_articles WHERE telegram_message_id = ?",
            (message_id,),
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        return {"url": row["url"], "title": row["title"], "source": row["source"]}


async def get_today_sent_count() -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT COUNT(*) FROM sent_articles WHERE date(sent_at) = date('now', 'localtime')"
        )
        row = await cursor.fetchone()
        return row[0] if row else 0
