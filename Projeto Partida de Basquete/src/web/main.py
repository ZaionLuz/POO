"""FastAPI Web Application for Basketball Simulator."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
import uvicorn
import os
from pathlib import Path

from src.storage.database import init_db, close_db, get_db_manager
from src.storage.repository import RepositoryFactory
from src.storage.models import Team, Player, Coach
from .routes import games, teams, players, league, simulation, ui
from .templates import templates


def seed_database(db_manager):
    """Seed database with NBA teams and players if empty."""
    from src.storage.repository import TeamRepository, PlayerRepository
    import random

    session = db_manager.get_session_sync()
    team_repo = TeamRepository(session)

    # Check if already seeded
    if session.query(Team).count() > 0:
        session.close()
        return

    print("Seeding database with NBA teams and players...")

    # Create NBA teams
    nba_teams = [
        {'name': 'Lakers', 'abbreviation': 'LAL', 'city': 'Los Angeles', 'conference': 'West', 'division': 'Pacific', 'primary_color': '#552583', 'secondary_color': '#FDB927', 'arena': 'Crypto.com Arena', 'founded_year': 1947, 'championships': 17},
        {'name': 'Celtics', 'abbreviation': 'BOS', 'city': 'Boston', 'conference': 'East', 'division': 'Atlantic', 'primary_color': '#007A33', 'secondary_color': '#BA9653', 'arena': 'TD Garden', 'founded_year': 1946, 'championships': 17},
        {'name': 'Warriors', 'abbreviation': 'GSW', 'city': 'Golden State', 'conference': 'West', 'division': 'Pacific', 'primary_color': '#1D428A', 'secondary_color': '#FFC72C', 'arena': 'Chase Center', 'founded_year': 1946, 'championships': 7},
        {'name': 'Bulls', 'abbreviation': 'CHI', 'city': 'Chicago', 'conference': 'East', 'division': 'Central', 'primary_color': '#CE1141', 'secondary_color': '#000000', 'arena': 'United Center', 'founded_year': 1966, 'championships': 6},
        {'name': 'Spurs', 'abbreviation': 'SAS', 'city': 'San Antonio', 'conference': 'West', 'division': 'Southwest', 'primary_color': '#C4CED4', 'secondary_color': '#000000', 'arena': 'Frost Bank Center', 'founded_year': 1967, 'championships': 5},
        {'name': 'Heat', 'abbreviation': 'MIA', 'city': 'Miami', 'conference': 'East', 'division': 'Southeast', 'primary_color': '#98002E', 'secondary_color': '#F9A01B', 'arena': 'Kaseya Center', 'founded_year': 1988, 'championships': 3},
        {'name': 'Nets', 'abbreviation': 'BKN', 'city': 'Brooklyn', 'conference': 'East', 'division': 'Atlantic', 'primary_color': '#000000', 'secondary_color': '#FFFFFF', 'arena': 'Barclays Center', 'founded_year': 1967, 'championships': 0},
        {'name': 'Bucks', 'abbreviation': 'MIL', 'city': 'Milwaukee', 'conference': 'East', 'division': 'Central', 'primary_color': '#00471B', 'secondary_color': '#EEE1C6', 'arena': 'Fiserv Forum', 'founded_year': 1968, 'championships': 2},
        {'name': 'Suns', 'abbreviation': 'PHX', 'city': 'Phoenix', 'conference': 'West', 'division': 'Pacific', 'primary_color': '#1D1160', 'secondary_color': '#E56020', 'arena': 'Footprint Center', 'founded_year': 1968, 'championships': 0},
        {'name': 'Nuggets', 'abbreviation': 'DEN', 'city': 'Denver', 'conference': 'West', 'division': 'Northwest', 'primary_color': '#0E2240', 'secondary_color': '#FEC524', 'arena': 'Ball Arena', 'founded_year': 1967, 'championships': 1},
    ]

    for t_data in nba_teams:
        team = Team(**t_data)
        session.add(team)
    session.commit()

    # Refresh to get IDs
    teams = session.query(Team).all()

    # Create players for each team
    positions = ['PG', 'SG', 'SF', 'PF', 'C']
    first_names = ['James', 'Stephen', 'Kevin', 'LeBron', 'Giannis', 'Luka', 'Nikola', 'Joel', 'Jayson', 'Damian', 'Kawhi', 'Anthony', 'Paul', 'Kyrie', 'Jimmy', 'Bam', 'Ja', 'Zion', 'Trae', 'Donovan', 'Devin', 'Bradley', 'Jrue', 'Khris', 'Klay', 'Draymond', 'Chris', 'DeMar', 'Zach', 'Julius', 'Fred', 'OG', 'Pascal', 'Scottie', 'Franz', 'Paolo', 'Cade', 'Jalen', 'Evan', 'Tyrese', 'LaMelo', 'Anthony', 'Tyler', 'Desmond', 'Josh', 'Jaren', 'Dillon', 'DeAnthony', 'Santi', 'Chet', 'Paolo', 'Jabari', 'Keegan', 'Bennedict', 'Jaden', 'Shaedon', 'Jalen', 'Jabari', 'Walker', 'Dyson', 'Ousmane', 'Jett', 'Trayce', 'Julian', 'Max', 'Kobe', 'Ausar', 'Amen', 'Bilal', 'Jarace', 'Taylor', 'Gradey', 'Keyonte', 'Brandon', 'Jordan', 'Noah', 'Jett', 'Kris', 'Julian', 'Toumani', 'Tidjane', 'Isaiah', 'Cody', 'Yves', 'Matas', 'Kasparas', 'Bobi', 'Juan', 'Pelle', 'Bobi', 'Adem', 'Tristan', 'Rob', 'Isaiah', 'Matas', 'Kasparas', 'Bobi', 'Juan', 'Pelle', 'Bobi', 'Adem', 'Tristan', 'Rob']

    last_names = ['Harden', 'Curry', 'Durant', 'James', 'Antetokounmpo', 'Doncic', 'Jokic', 'Embiid', 'Tatum', 'Lillard', 'Leonard', 'Davis', 'George', 'Irving', 'Butler', 'Adebayo', 'Morant', 'Williamson', 'Young', 'Mitchell', 'Booker', 'Beal', 'Holiday', 'Middleton', 'Thompson', 'Green', 'Paul', 'DeRozan', 'LaVine', 'Randle', 'VanVleet', 'Anunoby', 'Siakam', 'Barnes', 'Wagner', 'Banchero', 'Cunningham', 'Green', 'Mobley', 'Haliburton', 'Ball', 'Edwards', 'Bane', 'Brooks', 'Melton', 'Ayton', 'Clarke', 'Tillman', 'Aldama', 'Suggs', 'Banchero', 'Smith', 'Murray', 'Sharpe', 'Williams', 'Banchero', 'Ivey', 'Duren', 'Dieng', 'Sochan', 'Mathurin', 'Banchero', 'Henderson', 'Miller', 'Black', 'Whitmore', 'Clowney', 'Sensabaugh', 'Hawkins', 'Banchero', 'Henderson', 'Miller', 'Black', 'Whitmore', 'Clowney', 'Sensabaugh', 'Hawkins']

    team_names = {t.id: t for t in teams}

    for team_id, team in team_names.items():
        # Create 12-15 players per team
        num_players = random.randint(12, 15)
        used_jerseys = set()
        for i in range(num_players):
            pos = positions[i % 5]
            fn = random.choice(first_names)
            ln = random.choice(last_names)

            # Get unique jersey number
            jersey = random.randint(0, 99)
            while jersey in used_jerseys:
                jersey = random.randint(0, 99)
            used_jerseys.add(jersey)

            # Base attributes by position
            if pos == 'PG':
                attrs = {'ball_handling': 75, 'passing': 75, 'shooting_3': 70, 'speed': 75, 'perimeter_defense': 65, 'steal': 70, 'basketball_iq': 75, 'composure': 70, 'leadership': 70, 'shooting_2': 60, 'layup': 70}
            elif pos == 'SG':
                attrs = {'shooting_3': 80, 'shooting_2': 70, 'ball_handling': 65, 'perimeter_defense': 70, 'speed': 70, 'clutch': 70, 'passing': 60, 'offensive_rebound': 45, 'composure': 70}
            elif pos == 'SF':
                attrs = {'shooting_2': 70, 'shooting_3': 65, 'perimeter_defense': 70, 'interior_defense': 60, 'speed': 65, 'vertical': 70, 'ball_handling': 60, 'passing': 60, 'stamina': 70, 'offensive_rebound': 55, 'defensive_rebound': 60}
            elif pos == 'PF':
                attrs = {'interior_defense': 70, 'post_moves': 70, 'defensive_rebound': 75, 'offensive_rebound': 70, 'strength': 75, 'shooting_2': 65, 'block': 65, 'vertical': 65, 'stamina': 70}
            else:  # Center
                attrs = {'interior_defense': 80, 'block': 80, 'defensive_rebound': 85, 'offensive_rebound': 80, 'post_moves': 75, 'strength': 80, 'layup': 70, 'dunk': 75, 'stamina': 65}

            # Fill all attributes with defaults, then update with position-specific
            all_attrs = {
                'shooting_2': 50, 'shooting_3': 50, 'layup': 50, 'dunk': 50, 'post_moves': 50,
                'passing': 50, 'ball_handling': 50, 'offensive_rebound': 50,
                'perimeter_defense': 50, 'interior_defense': 50, 'steal': 50, 'block': 50, 'defensive_rebound': 50,
                'speed': 50, 'acceleration': 50, 'strength': 50, 'stamina': 50, 'vertical': 50, 'lateral_quickness': 50,
                'basketball_iq': 50, 'leadership': 50, 'composure': 50, 'consistency': 50, 'clutch': 50, 'work_ethic': 50,
            }
            all_attrs.update(attrs)

            # Add some randomness
            for k in all_attrs:
                all_attrs[k] = max(30, min(99, all_attrs[k] + random.randint(-10, 10)))

            overall = sum(all_attrs.values()) // len(all_attrs)

            player = Player(
                team_id=team_id,
                first_name=fn,
                last_name=ln,
                jersey_number=jersey,
                position=pos,
                height_cm=random.randint(180, 215),
                weight_kg=random.randint(80, 125),
                wingspan_cm=random.randint(190, 230),
                age=random.randint(19, 38),
                nationality='USA',
                college=random.choice(['Duke', 'Kentucky', 'Kansas', 'North Carolina', 'UCLA', 'Arizona', 'Gonzaga', 'Baylor', 'Villanova', 'Michigan', 'Texas', 'Florida', 'Ohio State', 'Tennessee', 'Arkansas', 'Creighton', 'Purdue', 'Houston', 'Alabama', 'Marquette']),
                contract_years=random.randint(0, 5),
                annual_salary=random.randint(1000000, 45000000),
                is_rookie_contract=random.choice([True, False]),
                overall=overall,
                potential=random.randint(overall, min(99, overall + 15)),
                development_trait=random.choice(['slow', 'normal', 'fast', 'late_bloomer']),
                peak_age=random.randint(25, 30),
                **all_attrs
            )
            session.add(player)

    # Create coaches
    for team_id, team in team_names.items():
        coach = Coach(
            team_id=team_id,
            name=f'Coach {random.choice(last_names)}',
            offensive_scheme=random.choice(['motion', 'pick_and_roll', 'isolation', 'post_up', 'transition']),
            defensive_scheme=random.choice(['individual', 'zone', 'press', 'switch', 'drop']),
            pace=random.randint(40, 80),
            three_point_rate=random.randint(25, 50),
            inside_rate=random.randint(30, 60),
            defensive_pressure=random.randint(30, 70),
            offensive_rebound_rate=random.randint(30, 70),
        )
        session.add(coach)

    session.commit()
    print(f'Teams: {session.query(Team).count()}')
    print(f'Players: {session.query(Player).count()}')
    print(f'Coaches: {session.query(Coach).count()}')
    session.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    # Use persistent database in project directory
    db_path = str(Path(__file__).parent.parent.parent / "basketball_web.db")
    init_db(db_path)
    db_manager = get_db_manager(db_path)
    app.state.db_manager = db_manager
    app.state.repos = RepositoryFactory(db_manager.get_session_sync())

    # Seed database with initial data
    seed_database(db_manager)

    yield
    # Shutdown
    close_db()


app = FastAPI(
    title="Basketball Simulator Pro API",
    description="Professional Basketball Simulation with Web UI",
    version="2.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files
app.mount("/static", StaticFiles(directory="src/web/static"), name="static")

# Include routers
app.include_router(ui.router, tags=["UI"])
app.include_router(games.router, prefix="/api/games", tags=["Games"])
app.include_router(teams.router, prefix="/api/teams", tags=["Teams"])
app.include_router(players.router, prefix="/api/players", tags=["Players"])
app.include_router(league.router, prefix="/api/league", tags=["League"])
app.include_router(simulation.router, prefix="/api/sim", tags=["Simulation"])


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
    return templates.TemplateResponse("simulation.html", {"request": request})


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