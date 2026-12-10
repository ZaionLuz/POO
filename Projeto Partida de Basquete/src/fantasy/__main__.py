"""CLI do fantasy.

    python -m src.fantasy rodada           # fecha a rodada atual (simula, pontua e abre a próxima)
    python -m src.fantasy status           # mostra a rodada aberta e o top 5
    python -m src.fantasy vapid            # gera as chaves das notificações push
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
    ap.add_argument("acao", choices=["rodada", "status", "vapid"])
    ap.add_argument("--db", default=os.environ.get("BASKETBALL_WEB_DB")
                    or str(Path(__file__).resolve().parents[2] / "basketball_web.db"))
    a = ap.parse_args()
    if a.acao == "vapid":
        from .webpush import generate_vapid_keys
        priv, pub = generate_vapid_keys()
        print("Guarde no servidor (segredo):\n  VAPID_PRIVATE_KEY=" + priv)
        print("Pública (o app busca sozinho em /api/fantasy/push/key):\n  " + pub)
        print("Defina também VAPID_SUBJECT=mailto:seu-email")
        return
    db = DatabaseManager(a.db)
    session = db.get_session_sync()
    seed_database(session)
    svc = FantasyService(session)
    if a.acao == "rodada":
        res = svc.process_round()
        res["notified"] = svc.notify_round_closed(res["round_id"])
        print(res)
    rnd = svc.current_round()
    print(f"Mercado aberto: {svc.round_label(rnd)}")
    for r in svc.ranking(limit=5):
        print(f"{r['position']:>3}. {r['team_name']:<30} {r['total_points']:>8.1f} pts")
    db.close()


if __name__ == "__main__":
    main()
