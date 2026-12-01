from pydantic import BaseModel, Field


class StockAdjustment(BaseModel):
    product_id: str = Field(min_length=1, max_length=100)
    quantity_delta: float
    reason: str = Field(min_length=1, max_length=500)
