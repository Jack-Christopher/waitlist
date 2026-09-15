from datetime import datetime

from pydantic import BaseModel, Field


class LoginIn(BaseModel):
    email: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class HostMeOut(BaseModel):
    id: int
    email: str
    restaurant_id: int
    restaurant_slug: str
    restaurant_name: str


class JoinTicketIn(BaseModel):
    display_name: str = Field(min_length=1, max_length=80)
    country_code: str = Field(min_length=2, max_length=5)
    national_number: str = Field(min_length=4, max_length=15)
    party_size: int = Field(ge=1, le=20)
    device_id: str = Field(min_length=8, max_length=64)


class TicketOut(BaseModel):
    token: str
    display_name: str
    party_size: int
    status: str
    position: int | None
    eta_minutes: int | None
    can_cancel: bool
    can_confirm: bool
    restaurant_slug: str | None = None


class TicketCreatedOut(TicketOut):
    pass


class HostTicketOut(BaseModel):
    id: int
    display_name: str
    phone_e164: str
    party_size: int
    status: str
    position: int | None
    joined_at: datetime
    called_at: datetime | None = None


class HostQueueOut(BaseModel):
    called: list[HostTicketOut]
    waiting: list[HostTicketOut]
    on_the_way: list[HostTicketOut]


class QueueOrderIn(BaseModel):
    waiting_ids: list[int] = Field(min_length=0)


class ReportOut(BaseModel):
    date: str
    joined: int
    seated: int
    left_without_sitting: int
    no_shows: int
    avg_wait_minutes: float | None
