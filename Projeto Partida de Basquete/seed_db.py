"""CLI para popular o banco de dados.

Uso:
    python seed_db.py            # popula apenas se estiver vazio
    python seed_db.py --reset    # apaga tudo e recria (pede confirmação)
    python seed_db.py --reset -y # sem confirmação
"""
import argparse

from src.storage.database import get_db_manager
from src.storage.models import Coach, Player, Team
from src.storage.seed import seed_database


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Popula o banco com times e jogadores.")
    parser.add_argument("--db", default="basketball.db", help="caminho do arquivo SQLite")
    parser.add_argument("--reset", action="store_true", help="apaga os dados existentes antes")
    parser.add_argument("-y", "--yes", action="store_true", help="não pedir confirmação")
    parser.add_argument("--seed", type=int, default=None, help="semente aleatória")
    args = parser.parse_args(argv)

    if args.reset and not args.yes:
        resp = input(f"Isso vai APAGAR todos os dados de {args.db}. Continuar? [s/N] ")
        if resp.strip().lower() not in ("s", "sim", "y", "yes"):
            print("Cancelado.")
            return 1

    session = get_db_manager(args.db).get_session_sync()
    try:
        inserted = seed_database(session, reset=args.reset, seed=args.seed)
        if not inserted:
            print("Banco já possui dados. Use --reset para recriar.")
        print(f"Times: {session.query(Team).count()}")
        print(f"Jogadores: {session.query(Player).count()}")
        print(f"Técnicos: {session.query(Coach).count()}")
    finally:
        session.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
