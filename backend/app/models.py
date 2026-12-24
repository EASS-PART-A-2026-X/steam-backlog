from enum import Enum

from sqlmodel import Field, SQLModel


class GameStatus(str, Enum):
    BACKLOG = "backlog"
    PLAYING = "playing"
    COMPLETED = "completed"
    DROPPED = "dropped"


class GameBase(SQLModel):
    title: str = Field(index=True, min_length=1)
    platform: str = Field(default="PC", min_length=1)
    genre: str = Field(default="Other", min_length=1)
    status: GameStatus = Field(default=GameStatus.BACKLOG)
    hours_played: float = Field(default=0.0, ge=0.0)
    estimated_hours: float = Field(default=10.0, gt=0.0)
    rating: int | None = Field(default=None, ge=1, le=10)


class Game(GameBase, table=True):
    id: int | None = Field(default=None, primary_key=True)


class GameCreate(GameBase):
    pass


class GameUpdate(SQLModel):
    title: str | None = None
    platform: str | None = None
    genre: str | None = None
    status: GameStatus | None = None
    hours_played: float | None = None
    estimated_hours: float | None = Field(default=None, gt=0.0)
    rating: int | None = None
