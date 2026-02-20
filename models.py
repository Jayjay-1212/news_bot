from dataclasses import dataclass


@dataclass
class Article:
    url: str
    title: str
    source: str
    published_at: str
    summary: str = ""
