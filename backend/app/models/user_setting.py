from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class UserSetting(Base):
    __tablename__ = "user_settings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False, index=True)
    living_environment = Column(
        String(50),
        nullable=False,
        default="一人暮らし",
        server_default="一人暮らし",
    )
    page_size = Column(Integer, nullable=False, default=20, server_default="20")
    theme = Column(String(20), nullable=False, default="light", server_default="light")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="settings")
