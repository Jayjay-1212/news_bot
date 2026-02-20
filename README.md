# 한국 M&A/자본시장 뉴스 텔레그램 봇

더벨, 인베스트조선, 마켓인사이트(한경)에서 M&A 및 자본시장 관련 뉴스를 자동으로 수집하여 텔레그램으로 전송합니다.

## 기능

- 10분 간격 자동 크롤링 (더벨 · 인베스트조선 · 마켓인사이트)
- M&A/자본시장 키워드 자동 필터링
- SQLite 기반 중복 전송 방지
- `/status` 명령어로 봇 상태 확인
- 전송 실패 시 자동 재시도 (최대 3회)

## 설치

### 1. 의존성 설치

```bash
# uv 사용 시 (권장)
uv pip install -r requirements.txt

# pip 사용 시
pip install -r requirements.txt

# playwright 브라우저 설치 (JS 렌더링 필요 시)
playwright install chromium
```

### 2. 환경변수 설정

```bash
cp .env.example .env
```

`.env` 파일을 열어 아래 값을 입력합니다:

```
TELEGRAM_BOT_TOKEN=123456:ABC-DEF...
TELEGRAM_CHAT_ID=-100123456789
```

### 3. 텔레그램 봇 생성

1. 텔레그램에서 [@BotFather](https://t.me/BotFather) 검색 → `/newbot` 명령어로 봇 생성
2. 발급받은 **Bot Token**을 `.env`의 `TELEGRAM_BOT_TOKEN`에 입력
3. Chat ID 확인:
   - 봇을 그룹에 추가하거나 1:1 채팅 시작
   - `https://api.telegram.org/bot<TOKEN>/getUpdates` 접속하여 `chat.id` 확인
   - 해당 값을 `.env`의 `TELEGRAM_CHAT_ID`에 입력

## 실행

```bash
python main.py
```

시작 즉시 1회 크롤링 후, 설정된 간격(기본 10분)마다 반복 실행됩니다.

## 텔레그램 명령어

| 명령어 | 설명 |
|--------|------|
| `/status` | 마지막 크롤링 시각, 오늘 전송 건수 확인 |

## systemd 서비스 등록 (Linux)

`/etc/systemd/system/news-bot.service` 파일 생성:

```ini
[Unit]
Description=M&A News Telegram Bot
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/news_bot
ExecStart=/home/ubuntu/.local/bin/python main.py
Restart=on-failure
RestartSec=30

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable news-bot
sudo systemctl start news-bot

# 로그 확인
sudo journalctl -u news-bot -f
```

## 키워드 필터

다음 키워드가 제목 또는 요약에 포함된 기사만 전송됩니다:

M&A, 인수합병, 매각, 지분, 투자, IPO, 상장, 유상증자, 회사채, 리파이낸싱,
사모펀드, PEF, PE, VC, 벤처캐피탈, LP, GP, 블라인드펀드, 딜, 바이아웃,
자본시장, 구조화금융, ABS, ABSTB, 유동화, 메자닌, CB, BW, EB

키워드 수정은 `config.py`의 `KEYWORDS` 리스트를 편집하면 됩니다.

## 디렉토리 구조

```
news_bot/
├── main.py                     # 진입점 및 스케줄러
├── config.py                   # 환경변수 로드
├── database.py                 # SQLite 중복 체크
├── models.py                   # Article 데이터 모델
├── agents/
│   ├── base_agent.py           # 공통 크롤링 인터페이스
│   ├── thebell_agent.py        # 더벨 크롤러
│   ├── investchosun_agent.py   # 인베스트조선 크롤러
│   └── marketinsight_agent.py  # 마켓인사이트 크롤러
├── sender/
│   └── telegram_sender.py      # 텔레그램 전송
├── .env.example
├── requirements.txt
└── README.md
```
