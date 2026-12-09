# 🏀 Basketball Simulator Pro

**Professional-grade basketball simulation with three graphical interfaces: Web Dashboard, Terminal UI (TUI), and Desktop App (PyGame).**

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109%2B-009688.svg)](https://fastapi.tiangolo.com)
[![Textual](https://img.shields.io/badge/Textual-0.52%2B-1A1A2E.svg)](https://textual.textualize.io)
[![PyGame](https://img.shields.io/badge/PyGame-2.5%2B-000000.svg)](https://pygame.org)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](../LICENSE)

---

## 🎮 Three Ways to Play

| Interface | Description | Best For |
|-----------|-------------|----------|
| **🌐 Web Dashboard** | FastAPI + Tailwind CSS + Chart.js + Alpine.js | Management, analysis, multi-user |
| **🖥️ Terminal UI (TUI)** | Textual framework with rich widgets | Keyboard warriors, servers, SSH |
| **🎮 Desktop App** | PyGame with court rendering & animations | Visual simulation, local play |

---

## ✨ Features

### 🏀 Core Simulation Engine
- **Physics-based shot mechanics** — Realistic NBA probability curves by distance, defender pressure, fatigue
- **Momentum/Psychology system** — Hot/cold streaks, confidence modifiers, crowd energy, home court advantage
- **Rebound physics** — Positioning, box-out mechanics, offensive/defensive rebound rates
- **Play-by-play engine** — 9 play types (isolation, pick-and-roll, spot-up, transition, post-up, cut, handoff, putback, heave) × 5 defensive actions
- **Fatigue & Injury system** — Stamina decay, substitution logic, injury risk by workload
- **Coach AI** — Tactical rotations, matchup targeting, pace control, timeout management

### 💾 Persistence Layer (SQLAlchemy + SQLite)
- **Models**: Team, Player, Coach, Game, Season, PlayerSeasonStats, GameEvent
- **Repository pattern** for clean data access
- **Alembic migrations** for schema evolution
- **Auto-seeding** with 10 NBA teams, 135+ players, 10 coaches

### 🌐 Web Dashboard (FastAPI)
- **REST API**: Teams, Players, League, Games, Simulation endpoints
- **WebSocket**: Real-time live game updates
- **Interactive UI**: Team/player management, league standings, game replay, shot charts
- **Charts**: Chart.js for stats visualization, momentum tracking
- **Auto-seeding** on first run

### 🖥️ Terminal UI (Textual)
- **Main Menu** → Quick Game, Team Management, League Mode, Players, Settings
- **Live Game Screen**: Scoreboard, play-by-play log, shot chart, momentum bars
- **Keyboard shortcuts**: Space (pause), → (next play), F5 (quarter), F6 (full game)
- **Rich widgets**: Data tables, sparklines, animated bars

### 🎮 Desktop App (PyGame)
- **Basketball court rendering** with player positions
- **Live scoreboard** with quarter/time/possession
- **Play-by-play log** with color-coded events
- **Momentum visualization** for both teams
- **Controls**: Space (play), → (next), F5 (quarter), F6 (game), R (reset)

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- pip

### Installation

```bash
# Clone repo
git clone https://github.com/ZaionLuz/POO.git
cd POO

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install core dependencies (Web + TUI)
pip install -e .

# For Desktop App (requires Python ≤ 3.14 for pygame wheels)
pip install -e .[desktop]

# Or install all
pip install -e .[dev,desktop]
```

### Run the Applications

```bash
# Web Dashboard (default: http://127.0.0.1:8000)
python -m src.web.main

# Terminal UI
python tui_main.py

# Desktop App (PyGame)
python desktop_main.py
```

---

## 🎯 Usage Guide

### Web Dashboard
1. Open http://127.0.0.1:8000
2. Navigate: **Teams** → Create/manage rosters
3. **Simulation** → Quick game or full season
4. **League** → Standings, schedule, playoff bracket
5. **Games** → Replay with shot charts & momentum

### Terminal UI (TUI)
```
Keys:
  1 / Ctrl+G  → Quick Game
  2 / Ctrl+T  → Team Management
  3 / Ctrl+L  → League Mode
  4 / Ctrl+P  → Player Details
  Space       → Pause/Resume
  → (Right)   → Next Play
  F5          → Simulate Quarter
  F6          → Simulate Full Game
  Q / Esc     → Back/Quit
```

### Desktop App (PyGame)
```
Keys:
  Space       → Play/Pause Simulation
  → (Right)   → Next Play
  F5          → Simulate Quarter
  F6          → Simulate Full Game
  R           → Reset Game
  Esc         → Quit
```

---

## 📁 Project Structure

```
POO/
├── src/
│   ├── atributos.py          # Player attribute enums
│   ├── eventos.py            # Game event system
│   ├── jogador.py            # Unified player classes (Armador, Ala, Pivo)
│   ├── tecnico.py            # Coach/team management
│   │
│   ├── simulation/           # Core simulation engine
│   │   ├── engine.py         # High-level orchestration
│   │   ├── physics.py        # Shot probability curves
│   │   ├── momentum.py       # Psychology/momentum system
│   │   └── play_by_play.py   # Possession-by-possession engine
│   │
│   ├── storage/              # Persistence layer
│   │   ├── database.py       # DB manager (singleton)
│   │   ├── models.py         # SQLAlchemy models
│   │   └── repository.py     # Repository pattern
│   │
│   ├── web/                  # FastAPI Web Dashboard
│   │   ├── main.py           # App factory + routes
│   │   ├── templates.py      # Jinja2 environment
│   │   ├── schemas.py        # Pydantic models
│   │   ├── routes/           # API endpoints
│   │   └── templates/        # Jinja2 + Alpine.js templates
│   │
│   ├── tui/                  # Textual Terminal UI
│   │   ├── app.py            # Main TUI application
│   │   ├── screens.py        # Screen classes
│   │   └── widgets.py        # Reusable widgets
│   │
│   └── desktop/              # PyGame Desktop App
│       └── app.py            # Main desktop application
│
├── seed_db.py                # Database seeding script
├── tui_main.py               # TUI entry point
├── desktop_main.py           # Desktop entry point
├── pyproject.toml            # Project config
└── README.md
```

---

## 🔧 Configuration

### Game Settings (via Web UI or config)
- Quarter length: 6/12 minutes
- Enable/disable: Momentum, Fatigue, Injuries
- Home court advantage: ±3% shot probability
- Simulation speed: Real-time / Fast / Instant

### Environment Variables
```bash
DATABASE_URL=sqlite:///basketball.db    # Default
DEBUG=true                              # Enable debug logs
```

---

## 🧪 Testing

```bash
# Run all tests
pytest -v

# With coverage
pytest --cov=src --cov-report=html

# Specific modules
pytest tests/test_simulation.py -v
pytest tests/test_storage.py -v
pytest tests/test_web.py -v
```

---

## 📊 Simulation Details

### Shot Probability Model
```
Base% × Distance Factor × Defense Factor × Fatigue Factor × Momentum Modifier
```
- **Distance**: NBA-accurate curves (rim 60%, mid 40%, 3pt 35%, deep 28%)
- **Defense**: Contest quality (open +15%, light +5%, normal 0%, heavy -15%, smother -30%)
- **Fatigue**: Linear decay from 100% → 70% at max fatigue
- **Momentum**: ±15% based on hot/cold streaks

### Momentum System
- **Team Momentum**: Running score differential, recent makes/misses, crowd energy
- **Player Momentum**: Hot streaks (3+ makes), cold streaks (3+ misses), confidence
- **Effects**: Shot probability modifier, turnover rate, defensive intensity

### Play Types & Success Rates
| Play Type | Base Success | Best For |
|-----------|-------------|----------|
| Isolation | 42% | Elite scorers |
| Pick & Roll | 48% | Ball handlers + rollers |
| Spot Up | 52% | Catch-and-shoot specialists |
| Transition | 55% | Fast break |
| Post Up | 45% | Big men |
| Cut | 58% | Off-ball movers |
| Handoff | 46% | Motion offense |
| Putback | 62% | Offensive rebounders |
| Heave | 8% | End of quarter |

---

## 🗄️ Database Schema

### Core Tables
- **teams** — id, abbreviation, name, city, conference, division, arena, colors, record
- **players** — id, team_id, name, number, position, height, weight, birth_date, attributes (JSON), overall, is_active
- **coaches** — id, team_id, name, experience, preferred_pace, offensive/defensive schemes
- **games** — id, home/away_team_id, scores, mode, quarter_length, play_by_play (JSON), box_score (JSON), momentum_data (JSON)
- **seasons** — id, name, year, status, teams, schedule
- **player_season_stats** — Aggregated per-season stats

---

## 🛠️ Development

### Code Style
```bash
# Format
ruff format src/
black src/

# Lint
ruff check src/ --fix

# Type check
mypy src/
```

### Pre-commit
```bash
pre-commit install
pre-commit run --all-files
```

---

## 📦 Building & Distribution

```bash
# Build wheel
pip build

# Install from wheel
pip install dist/basketball_sim-2.0.0-py3-none-any.whl

# Desktop app (requires pygame wheel)
pip install dist/basketball_sim-2.0.0-py3-none-any.whl[desktop]
```

---

## 🤝 Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing`)
5. Open Pull Request

---

## 📄 License

MIT License — see [LICENSE](../LICENSE) for details.

---

## 👨‍💻 Author

**ZaionLuz** — [@ZaionLuz](https://github.com/ZaionLuz)

Built with ❤️ using Python, FastAPI, Textual, and PyGame.

---

## 🙏 Acknowledgments

- NBA Stats for reference data
- Textual team for the amazing TUI framework
- FastAPI for the modern web framework
- PyGame community for game development tools