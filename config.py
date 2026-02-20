import os
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID: str = os.getenv("TELEGRAM_CHAT_ID", "")
DB_PATH: str = os.getenv("DB_PATH", "./news.db")
CRAWL_INTERVAL_MINUTES: int = int(os.getenv("CRAWL_INTERVAL_MINUTES", "10"))
NOTION_TOKEN: str = os.getenv("NOTION_TOKEN", "")
NOTION_DATABASE_ID: str = os.getenv("NOTION_DATABASE_ID", "")
NOTION_PARENT_PAGE_ID: str = os.getenv("NOTION_PARENT_PAGE_ID", "")

# M&A / 자본시장 관련 키워드 필터
KEYWORDS: list[str] = [
    "M&A", "인수합병", "매각", "지분", "투자", "IPO", "상장", "유상증자",
    "회사채", "리파이낸싱", "사모펀드", "PEF", "PE", "VC", "벤처캐피탈",
    "LP", "GP", "블라인드펀드", "딜", "바이아웃", "자본시장", "구조화금융",
    "ABS", "ABSTB", "유동화", "메자닌", "CB", "BW", "EB",
]
