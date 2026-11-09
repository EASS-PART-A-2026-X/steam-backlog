from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlmodel import Session, col, select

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
