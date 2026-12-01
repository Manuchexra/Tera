from pydantic import BaseModel, Field


class DebtPayment(BaseModel):
    amount: float = Field(gt=0)
    note: str | None = Field(default=None, max_length=500)
