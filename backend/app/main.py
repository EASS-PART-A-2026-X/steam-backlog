from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlmodel import Session, col, select

from app.ai_client import (
    AIClient,
    AIServiceBadOutput,
    AIServiceUnavailable,
    Recommendation,
    RecommendInput,
    get_ai_client,
)
from app.database import create_db_and_tables, get_session
from app.models import Game, GameCreate, GameStatus, GameUpdate


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    yield


app = FastAPI(title="Steam Backlog API", lifespan=lifespan)


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/games", response_model=Game, status_code=status.HTTP_201_CREATED)
def create_game(game: GameCreate, session: Session = Depends(get_session)):
    query = select(Game).where(
        col(Game.title).ilike(game.title),
        Game.platform == game.platform,
    )
    existing_game = session.exec(query).first()
    if existing_game:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Game '{game.title}' on {game.platform} already exists in backlog.",
        )

    db_game = Game.model_validate(game)
    if db_game.status == GameStatus.BACKLOG:
        db_game.hours_played = 0.0
    session.add(db_game)
    session.commit()
    session.refresh(db_game)
    return db_game


@app.get("/games", response_model=list[Game])
def read_games(
    status: GameStatus | None = None,
    platform: str | None = None,
    offset: int = 0,
    limit: int = Query(default=100, le=100),
    session: Session = Depends(get_session),
):
    query = select(Game)
    if status:
        query = query.where(Game.status == status)
    if platform:
        query = query.where(Game.platform == platform)
    games = session.exec(query.offset(offset).limit(limit)).all()
    return games


@app.post("/games/recommend", response_model=Recommendation)
def recommend_game(
    req: RecommendInput,
    session: Session = Depends(get_session),
    ai_client: AIClient = Depends(get_ai_client),
):
    games = session.exec(select(Game).limit(100)).all()
    if not games:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Add at least one game to your backlog before asking for a recommendation.",
        )

    snapshots = [
        {
            "title": g.title,
            "platform": g.platform,
            "genre": g.genre,
            "status": g.status.value,
            "hours_played": g.hours_played,
            "estimated_hours": g.estimated_hours,
            "rating": g.rating,
        }
        for g in games
    ]
    try:
        return ai_client.recommend(
            mood=req.mood,
            available_minutes=req.available_minutes,
            games=snapshots,
            play_preference=req.play_preference,
            priority=req.priority,
        )
    except AIServiceUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI service unavailable",
        ) from exc
    except AIServiceBadOutput as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI service returned invalid output",
        ) from exc


@app.get("/games/{game_id}", response_model=Game)
def read_game(game_id: int, session: Session = Depends(get_session)):
    game = session.get(Game, game_id)
    if not game:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Game not found"
        )
    return game


@app.patch("/games/{game_id}", response_model=Game)
@app.put("/games/{game_id}", response_model=Game)
def update_game(
    game_id: int, game_update: GameUpdate, session: Session = Depends(get_session)
):
    db_game = session.get(Game, game_id)
    if not db_game:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Game not found"
        )

    game_data = game_update.model_dump(exclude_unset=True)
    db_game.sqlmodel_update(game_data)
    if db_game.status == GameStatus.BACKLOG:
        db_game.hours_played = 0.0
    session.add(db_game)
    session.commit()
    session.refresh(db_game)
    return db_game


@app.delete("/games/{game_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_game(game_id: int, session: Session = Depends(get_session)):
    game = session.get(Game, game_id)
    if not game:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Game not found"
        )
    session.delete(game)
    session.commit()
