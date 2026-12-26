from sqlalchemy import Column, Integer, String, Text, DateTime
from sqlalchemy.sql import func
from .database import Base

class SavedTrip(Base):
    __tablename__ = "saved_trips"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    destination = Column(String(200), nullable=False)
    start_location = Column(String(200), nullable=False)
    trip_json = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
