from __future__ import annotations

import asyncio

from loguru import logger
from telegram import Bot
from telegram.constants import ParseMode

from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
from models import Article

MAX_RETRIES = 3
RETRY_DELAY = 5  # 초


class TelegramSender:
    def __init__(self) -> None:
        self._bot = Bot(token=TELEGRAM_BOT_TOKEN)

    def _format_message(self, article: Article) -> str:
        lines = [
            f"\U0001f4f0 [{article.source}]",
            f"\U0001f4cc {article.title}",
            f"\U0001f517 {article.url}",
        ]
        if article.published_at:
            lines.append(f"\u23f0 {article.published_at}")
        return "\n".join(lines)

    async def send_article(self, article: Article) -> int | None:
        message = self._format_message(article)

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                sent_message = await self._bot.send_message(
                    chat_id=TELEGRAM_CHAT_ID,
                    text=message,
                    disable_web_page_preview=False,
                )
                logger.info("전송 완료: {}", article.title[:40])
                return sent_message.message_id
            except Exception as e:
                logger.error(
                    "전송 실패 (시도 {}/{}): {} — {}",
                    attempt,
                    MAX_RETRIES,
                    article.title[:40],
                    e,
                )
                if attempt < MAX_RETRIES:
                    await asyncio.sleep(RETRY_DELAY)

        return None

    async def send_status(self, text: str) -> None:
        try:
            await self._bot.send_message(
                chat_id=TELEGRAM_CHAT_ID,
                text=text,
            )
        except Exception as e:
            logger.error("상태 메시지 전송 실패: {}", e)
