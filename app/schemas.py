"""Pydantic schemas for API requests and responses."""

from datetime import datetime

from pydantic import BaseModel, Field


class PostCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    content: str = Field(..., min_length=1)
    scheduled_at: datetime | None = None
    status: str = "draft"


class PostUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=255)
    content: str | None = Field(None, min_length=1)
    scheduled_at: datetime | None = None
    status: str | None = None


class PostResponse(BaseModel):
    id: int
    title: str
    content: str
    image_path: str | None
    image_generated_at: datetime | None = None
    image_style: str | None = None
    scheduled_at: datetime | None
    status: str
    published_at: datetime | None
    linkedin_post_url: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AIGenerateRequest(BaseModel):
    topic: str = Field(..., min_length=1)
    tone: str = "professional"
    length: str = "medium"


class AIGenerateResponse(BaseModel):
    content: str


class ImageGenerateRequest(BaseModel):
    style: str = "professional"


class ImageGenerateResponse(BaseModel):
    success: bool
    image_path: str
    image_url: str | None = None
    image_style: str | None = None


class MessageResponse(BaseModel):
    message: str
    status: str | None = None
