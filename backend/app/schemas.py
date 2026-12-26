from pydantic import BaseModel, Field
from typing import Optional, List

class TripRequest(BaseModel):
    start_location: str = Field(min_length=2, max_length=120)
    destination: str = Field(min_length=2, max_length=120)
    budget: float = Field(gt=0, le=100000000)
    days: int = Field(ge=1, le=30)
    travellers: int = Field(ge=1, le=50)
    travel_type: str = "Friends"
    preferences: List[str] = []
    transport: str = "Economical"
    accommodation: str = "Standard"
    start_date: Optional[str] = None
    additional_requirements: Optional[str] = None

class SaveTripRequest(BaseModel):
    trip: dict
