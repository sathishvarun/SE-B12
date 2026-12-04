"""Typed shapes the agents must return. The final report follows the six sections
asked for in the brief: competitors, complaints, market gap, positioning,
30-day launch plan and sources."""
from __future__ import annotations

from pydantic import BaseModel, Field


class Source(BaseModel):
    id: int = Field(description="Number used to cite this source, starting at 1")
    title: str
    url: str = Field(description="Full http(s) link to the page the fact came from")


class Competitor(BaseModel):
    name: str
    price: str = Field(description="Price as shown, e.g. 'Rs 180 per meal'")
    price_value: float | None = Field(default=None, description="The price as a plain number in rupees")
    channel: str = Field(description="Where they sell: Swiggy, Zomato, own app, WhatsApp, store...")
    strength: str
    weakness: str
    rating: float | None = Field(default=None, description="Google rating if found")
    source_ids: list[int] = Field(description="IDs of the sources that show this price")


class CompetitorScan(BaseModel):
    competitors: list[Competitor]
    sources: list[Source]


class Complaint(BaseModel):
    text: str
    competitors: list[str] = Field(default_factory=list)
    mentions: int | None = Field(default=None, description="How many reviews said this, if counted")
    source_ids: list[int] = Field(default_factory=list)


class WeekPlan(BaseModel):
    week: int = Field(ge=1, le=4)
    focus: str
    actions: list[str]


class KalamReport(BaseModel):
    title: str
    idea: str
    city: str
    target_customer: str = ""
    competitors: list[Competitor]
    complaints: list[Complaint]
    praises: list[str] = Field(default_factory=list, description="What customers like about the competitors")
    market_gap: str
    positioning: str = Field(description="A clear one-line offer with a price")
    launch_plan: list[WeekPlan]
    sources: list[Source]


SECTIONS = [
    ("competitors", "Key competitors"),
    ("complaints", "What customers complain about"),
    ("gap", "Market gap"),
    ("positioning", "Recommended positioning"),
    ("plan", "30-day launch plan"),
    ("sources", "Sources"),
]
