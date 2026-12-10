"""CLI do fantasy.

    python -m src.fantasy rodada           # fecha a rodada atual (simula, pontua e abre a próxima)
    python -m src.fantasy status           # mostra a rodada aberta e o top 5
Usa BASKETBALL_WEB_DB (caminho SQLite ou URL postgresql+psycopg://...).
"""
import argparse
import os
from pathlib import Path

from src.storage.database import DatabaseManager
from src.storage.seed import seed_database

from .service import FantasyService


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("acao", choices=["rodada", "status"])
    ap.add_argument("--db", default=os.environ.get("BASKETBALL_WEB_DB")
                    or str(Path(__file__).resolve().parents[2] / "basketball_web.db"))
    a = ap.parse_args()
    db = DatabaseManager(a.db)
    session = db.get_session_sync()
    seed_database(session)
    svc = FantasyService(session)
    if a.acao == "rodada":
        print(svc.process_round())
    rnd = svc.current_round()
    print(f"Mercado aberto: {svc.round_label(rnd)}")
    for r in svc.ranking(limit=5):
        print(f"{r['position']:>3}. {r['team_name']:<30} {r['total_points']:>8.1f} pts")
    db.close()


if __name__ == "__main__":
    main()
