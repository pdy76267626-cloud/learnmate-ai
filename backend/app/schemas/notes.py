import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import settings


class NoteCreate(BaseModel):
    document_id: uuid.UUID | None = None
    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1)
    note_type: Literal["summary", "memo"] = "memo"

    @field_validator("content")
    @classmethod
    def _content(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("내용을 입력하세요.")
        if len(v) > settings.max_note_chars:
            raise ValueError(f"노트는 {settings.max_note_chars}자까지 저장할 수 있습니다.")
        return v

    @field_validator("title")
    @classmethod
    def _title_nonblank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("제목을 입력하세요.")
        return v


class NoteUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    content: str | None = Field(default=None, min_length=1)

    @field_validator("title")
    @classmethod
    def _title(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError("제목을 입력하세요.")
        return v

    @field_validator("content")
    @classmethod
    def _content(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError("내용을 입력하세요.")
        if len(v) > settings.max_note_chars:
            raise ValueError(f"노트는 {settings.max_note_chars}자까지 저장할 수 있습니다.")
        return v


class NoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID | None
    title: str
    content: str
    note_type: str
    created_at: datetime
    updated_at: datetime
