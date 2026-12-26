from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Post:
    author: str
    text: str
    link: str
    published_at: datetime
