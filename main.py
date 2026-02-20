"""
한국 M&A / 자본시장 뉴스 텔레그램 봇
- 더벨, 인베스트조선, 마켓인사이트에서 10분 간격으로 뉴스를 수집하여 텔레그램으로 전송
"""

from __future__ import annotations

import asyncio
import sys
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from loguru import logger
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters

from config import CRAWL_INTERVAL_MINUTES, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
from database import get_today_sent_count, init_db, is_already_sent, mark_as_sent
from agents import TheBellAgent, InvestChosunAgent, MarketInsightAgent
from notion_saver import save_article_to_notion
from sender import TelegramSender

# ── 로깅 설정 ─────────────────────────────────────────────
logger.remove()
logger.add(sys.stderr, level="INFO", format="{time:HH:mm:ss} | {level:<7} | {message}")
logger.add("news_bot.log", rotation="10 MB", retention="7 days", level="DEBUG")

# ── 전역 상태 ─────────────────────────────────────────────
_last_crawl_time: str = "아직 실행 전"

# ── 크롤링 & 전송 루프 ───────────────────────────────────
async def crawl_and_send() -> None:
    global _last_crawl_time

    agents = [TheBellAgent(), InvestChosunAgent(), MarketInsightAgent()]
    sender = TelegramSender()

    # 모든 에이전트를 병렬 실행 (실패한 에이전트는 빈 리스트 반환)
    results = await asyncio.gather(
        *(agent.run() for agent in agents),
        return_exceptions=False,
    )

    new_count = 0
    for articles in results:
        for article in articles:
            if await is_already_sent(article.url):
                continue
            message_id = await sender.send_article(article)
            if message_id is not None:
                await mark_as_sent(article, telegram_message_id=message_id)
                new_count += 1
                await asyncio.sleep(1)  # 텔레그램 rate-limit 방지

    _last_crawl_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logger.info("크롤링 완료 — 신규 전송 {}건", new_count)

    # 에이전트 HTTP 클라이언트 정리
    for agent in agents:
        await agent.close()


# ── /status 텔레그램 명령어 ────────────────────────────────
async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    today_count = await get_today_sent_count()
    text = (
        f"\U0001f916 뉴스봇 상태\n"
        f"마지막 크롤링: {_last_crawl_time}\n"
        f"오늘 전송 건수: {today_count}건\n"
        f"크롤링 간격: {CRAWL_INTERVAL_MINUTES}분"
    )
    await update.message.reply_text(text)


# ── Notion 저장 핸들러 ────────────────────────────────────
def _parse_article_from_message(text: str) -> dict | None:
    """
    봇이 보낸 메시지 텍스트에서 제목/URL/출처를 파싱.
    메시지 형식:
        📰 [출처]
        📌 제목
        🔗 URL
        ⏰ 날짜 (선택)
    """
    lines = text.strip().splitlines()
    result = {"title": "", "url": "", "source": ""}
    for line in lines:
        if line.startswith("📰"):
            # "📰 [더벨]" → "더벨"
            inner = line.split("[", 1)[-1].rstrip("]").strip()
            result["source"] = inner
        elif line.startswith("📌"):
            result["title"] = line[1:].strip().lstrip("📌").strip()
        elif line.startswith("🔗"):
            result["url"] = line[1:].strip().lstrip("🔗").strip()
    if not result["url"]:
        return None
    return result


async def save_to_notion_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.info("저장 핸들러 호출됨 — user: {}, text: {}", update.effective_user.id, update.message.text)
    reply = update.message.reply_to_message
    if reply is None or not reply.text:
        await update.message.reply_text("기사 메시지에 답장으로 저장 명령을 사용하세요.")
        return

    article = _parse_article_from_message(reply.text)
    if article is None:
        await update.message.reply_text("기사 정보를 파싱할 수 없습니다. 봇이 보낸 기사 메시지에 답장해주세요.")
        return

    logger.info("파싱된 기사 — title: {}, url: {}", article["title"][:40], article["url"])
    await update.message.reply_text("Notion에 저장 중...")

    try:
        page_url = await save_article_to_notion(
            title=article["title"],
            url=article["url"],
            source=article["source"],
        )
        await update.message.reply_text(f"✅ Notion 저장 완료!\n{page_url}")
        logger.info("Notion 저장 완료: {} → {}", article["title"][:40], page_url)
    except Exception as e:
        logger.error("Notion 저장 실패: {}", e)
        await update.message.reply_text(f"❌ Notion 저장 실패:\n{e}")


# ── 메인 ──────────────────────────────────────────────────
async def main() -> None:
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logger.error("TELEGRAM_BOT_TOKEN 또는 TELEGRAM_CHAT_ID가 설정되지 않았습니다. .env 파일을 확인하세요.")
        sys.exit(1)

    # DB 초기화
    await init_db()

    # 텔레그램 봇 애플리케이션 (폴링 + /status 명령어)
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("status", status_command))

    # "저장" 답장 → Notion 저장 핸들러
    save_filter = (
        filters.REPLY
        & filters.TEXT
        & filters.Regex(r"^(저장|저장해줘|ㅈㅈ)$")
    )
    app.add_handler(MessageHandler(save_filter, save_to_notion_handler))

    # APScheduler 설정
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        crawl_and_send,
        "interval",
        minutes=CRAWL_INTERVAL_MINUTES,
        id="crawl_job",
        max_instances=1,
    )
    scheduler.start()
    logger.info("스케줄러 시작 — {}분 간격 크롤링", CRAWL_INTERVAL_MINUTES)

    # 즉시 1회 실행
    logger.info("초기 크롤링 실행...")
    await crawl_and_send()

    # 텔레그램 봇 폴링 시작 (blocking)
    async with app:
        await app.start()
        await app.updater.start_polling(drop_pending_updates=True)
        logger.info("텔레그램 봇 폴링 시작. Ctrl+C로 종료.")

        # 무한 대기 (Ctrl+C까지)
        try:
            while True:
                await asyncio.sleep(3600)
        except (KeyboardInterrupt, SystemExit):
            pass
        finally:
            scheduler.shutdown(wait=False)
            await app.updater.stop()
            await app.stop()
            logger.info("봇 종료.")


if __name__ == "__main__":
    asyncio.run(main())
