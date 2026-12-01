from pydantic import BaseModel, Field


class ReferenceItem(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    is_active: bool = True
