"""The shape of a "clean" record. This is the contract between scraping
and everything downstream (e.g. next week's RAG ingestion)."""

from pydantic import BaseModel, Field
from typing import Optional


class Book(BaseModel):
    # The 8 raw fields (Stage 3)
    title: str = Field(min_length=1)
    product_url: str = Field(pattern=r"^https?://")
    price_text: str = Field(min_length=1)
    availability_text: str = Field(min_length=1)
    rating_text: str = Field(min_length=1)
    description: Optional[str] = None
    source_page: str = Field(pattern=r"^https?://")
    fetched_at: str = Field(min_length=1)

    # The clean/normalized fields (Stage 4)
    price_gbp: float = Field(gt=0.0)
    in_stock: bool
    stock_count: Optional[int] = Field(default=None, ge=0)
    rating: int = Field(ge=1, le=5)

    def to_dict(self) -> dict:
        return self.model_dump()
