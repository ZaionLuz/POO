"""FastAPI Web Application for Basketball Simulator."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
import uvicorn
import asyncio
import logging
import os
from pathlib import Path

from src.storage.database import init_db, close_db, get_db_manager
from src.storage.repository import RepositoryFactory
from src.storage.models import Team, Player, Coach
from .routes import games, teams, players, league, simulation, ui, fantasy
from .templates import templates
from src.storage.seed import seed_database as _seed


def seed_database(db_manager):
    """Popula o banco se estiver vazio (lógica compartilhada em src.storage.seed)."""
    session = db_manager.get_session_sync()
    try:
        _seed(session)
    finally:
        session.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    # Use persistent database in project directory
    db_path = os.environ.get("BASKETBALL_WEB_DB") or str(Path(__file__).parent.parent.parent / "basketball_web.db")
    init_db(db_path)
    db_manager = get_db_manager(db_path)
    app.state.db_manager = db_manager
    app.state.repos = RepositoryFactory(db_manager.get_session_sync())

    # Seed database with initial data
    seed_database(db_manager)

    # Fantasy: fecha rodadas sozinho a cada N minutos (ex.: FANTASY_ROUND_MINUTES=1440 = diária)
    task = None
    minutes = float(os.environ.get("FANTASY_ROUND_MINUTES", "0") or 0)
    if minutes > 0:
        task = asyncio.create_task(_round_scheduler(minutes))

    yield
    # Shutdown
    if task:
        task.cancel()
    close_db()


async def _round_scheduler(minutes: float) -> None:
    from starlette.concurrency import run_in_threadpool
    while True:
        await asyncio.sleep(minutes * 60)
        try:
            await run_in_threadpool(fantasy.process_round_job)
        except Exception:  # pragma: no cover - mantém o servidor de pé
            logging.getLogger(__name__).exception("Falha ao processar rodada do fantasy")


app = FastAPI(
    title="Basketball Simulator Pro API",
    description="Professional Basketball Simulation with Web UI",
    version="2.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("CORS_ORIGINS", "*").split(",") if o.strip()],
    allow_credentials=False,  # autenticação por token Bearer, sem cookies
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files
STATIC_DIR = Path(__file__).resolve().parent / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Include routers
app.include_router(ui.router, tags=["UI"])
app.include_router(games.router, prefix="/api/games", tags=["Games"])
app.include_router(teams.router, prefix="/api/teams", tags=["Teams"])
app.include_router(players.router, prefix="/api/players", tags=["Players"])
app.include_router(league.router, prefix="/api/league", tags=["League"])
app.include_router(simulation.router, prefix="/api/sim", tags=["Simulation"])
app.include_router(fantasy.router, prefix="/api/fantasy", tags=["Fantasy"])

# App mobile (PWA) do fantasy: abra /app no celular e "Adicionar à tela inicial"
APP_DIR = Path(__file__).resolve().parent / "mobile"
APP_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/app", StaticFiles(directory=str(APP_DIR), html=True), name="mobile")


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Página inicial - Dashboard."""
    return templates.TemplateResponse(request, "index.html", {"request": request})


@app.get("/game/{game_id}", response_class=HTMLResponse)
async def game_view(request: Request, game_id: int):
    """Visualização de jogo ao vivo."""
    return templates.TemplateResponse(request, "game.html", {"request": request, "game_id": game_id})


@app.get("/teams", response_class=HTMLResponse)
async def teams_view(request: Request):
    """Lista de times."""
    return templates.TemplateResponse(request, "teams.html", {"request": request})


@app.get("/teams/{team_id}", response_class=HTMLResponse)
async def team_detail(request: Request, team_id: int):
    """Detalhes do time."""
    return templates.TemplateResponse(request, "team_detail.html", {"request": request, "team_id": team_id})


@app.get("/players", response_class=HTMLResponse)
async def players_view(request: Request):
    """Lista de jogadores."""
    return templates.TemplateResponse(request, "players.html", {"request": request})


@app.get("/league", response_class=HTMLResponse)
async def league_view(request: Request):
    """Modo liga."""
    return templates.TemplateResponse(request, "league.html", {"request": request})


@app.get("/simulation", response_class=HTMLResponse)
async def simulation_view(request: Request):
    """Configuração de simulação."""
    return templates.TemplateResponse(request, "simulation.html", {"request": request})


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok", "version": "2.0.0"}


@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    return templates.TemplateResponse(request, "404.html", {"request": request}, status_code=404)


@app.exception_handler(500)
async def internal_error_handler(request: Request, exc):
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )


def run_web(host: str = "0.0.0.0", port: int = 8000, reload: bool = True):
    """Run the web server."""
    uvicorn.run(
        "src.web.main:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info"
    )


if __name__ == "__main__":
    run_web()