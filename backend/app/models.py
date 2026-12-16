from typing import Any
from pydantic import BaseModel, Field


class NewsItem(BaseModel):
    id: int
    title: str
    summary: str
    content: str
    source: str
    url: str
    published_at: str
    currencies: list[str] = Field(default_factory=list)
    sentiment_label: str = "neutral"
    sentiment_score: float = 0.0
    keywords: list[str] = Field(default_factory=list)


class EconomicEventItem(BaseModel):
    id: int
    title: str
    country: str
    event_date: str
    impact: str
    forecast: str = ""
    previous: str = ""
    actual: str = ""
    notes: str = ""


class CitationItem(BaseModel):
    type: str  # "news" | "calendar"
    id: int
    title: str
    source: str
    date: str
    url: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChatHistoryTurn(BaseModel):
    role: str
    content: str
    rag_context: dict[str, Any] = Field(default_factory=dict)


class ChatRequest(BaseModel):
    session_id: str | None = None
    message: str = Field(..., min_length=1, max_length=2000)
    currency_filter: str | None = None
    history: list[ChatHistoryTurn] = Field(default_factory=list)


class ChatMessageOut(BaseModel):
    id: int
    session_id: str
    role: str
    content: str
    citations: list[CitationItem] = Field(default_factory=list)
    rag_context: dict[str, Any] = Field(default_factory=dict)
    llm_status: str = "placeholder"
    created_at: str


class ChatResponse(BaseModel):
    session_id: str
    user_message: ChatMessageOut
    assistant_message: ChatMessageOut
    llm_configured: bool
    llm_provider: str


class ChatSessionOut(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str
    message_count: int = 0


class CurrencySentimentOut(BaseModel):
    currency: str
    article_count: int
    bullish_count: int
    bearish_count: int
    neutral_count: int
    average_score: float
    bias: str
    high_impact_events: int
    latest_headline: str | None = None


class MarketAnalyticsOut(BaseModel):
    generated_at: str
    selected_currency: str = "ALL"
    total_articles: int
    total_events: int
    high_impact_events_count: int
    overall_sentiment: str
    overall_score: float
    sentiment_distribution: dict[str, int]
    currencies: list[CurrencySentimentOut]
    top_catalysts: list[dict[str, Any]]
    recent_articles: list[dict[str, Any]] = Field(default_factory=list)
    upcoming_events: list[dict[str, Any]] = Field(default_factory=list)
    llm_status: str


class DailyBriefingOut(BaseModel):
    id: int | None = None
    briefing_date: str
    market_mood: str
    headline: str
    executive_summary: str
    key_highlights: list[str]
    high_impact_events: list[dict[str, Any]]
    currency_outlooks: list[dict[str, Any]]
    sources_count: int
    generated_by: str
    created_at: str


class SyncResponse(BaseModel):
    news_added: int
    events_added: int
    events_updated: int = 0
    active_sources: list[str] = Field(default_factory=list)
    mode: str
    message: str
    synced_at: str
