from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class SourceType(Enum):
    GOVERNMENT = "政府/机构"
    UNIVERSITY = "高校"
    RESEARCH = "研究机构"
    INDUSTRY_ASSOC = "行业协会"
    NEWS = "新闻"
    ENTERPRISE = "企业"
    POPULAR_SCIENCE = "科普/百科"
    OTHER = "其他"


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str = ""
    domain: str = ""
    source_type: SourceType = SourceType.OTHER
    relevance_score: float = 0.0
    rank: int = 0
    content_fetched: bool = False
    content: Optional[str] = None
    raw_content: Optional[str] = None
    fetch_error: Optional[str] = None


@dataclass
class SearchReport:
    query: str = ""
    engine_used: str = ""
    total_results: int = 0
    successful_fetches: int = 0
    final_results: int = 0
    results: list = field(default_factory=list)
    summary: str = ""
    debug_info: dict = field(default_factory=dict)
