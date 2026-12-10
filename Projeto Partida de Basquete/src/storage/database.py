"""Database manager for SQLite persistence."""

from contextlib import contextmanager
from pathlib import Path
from typing import Generator, Optional
import logging

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from .models import Base

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Gerenciador de banco de dados SQLite."""

    def __init__(self, db_path: str = "basketball.db", echo: bool = False):
        self.db_path = Path(db_path).resolve()
        self.engine = None
        self.SessionLocal = None
        self._initialize(echo)

    def _initialize(self, echo: bool) -> None:
        """Inicializa engine e cria tabelas."""
        # SQLite com configurações otimizadas
        # Aceita caminho de arquivo SQLite ou URL completa (ex.: postgresql+psycopg://... em produção)
        url = self.db_path if "://" in str(self.db_path) else f"sqlite:///{self.db_path}"
        is_sqlite = url.startswith("sqlite")
        kwargs = {"echo": echo}
        if is_sqlite:
            kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
            if str(self.db_path) in (":memory:", "") or url.endswith(":memory:"):
                kwargs["poolclass"] = StaticPool
        else:
            kwargs["pool_pre_ping"] = True
        self.engine = create_engine(url, **kwargs)

        # Habilitar foreign keys no SQLite
        def set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA cache_size=-32768")  # 32MB cache
            cursor.execute("PRAGMA temp_store=MEMORY")
            cursor.execute("PRAGMA mmap_size=268435456")  # 256MB mmap
            cursor.close()

        if is_sqlite:
            event.listen(self.engine, "connect", set_sqlite_pragma)

        self.SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=self.engine,
            expire_on_commit=False,
        )

        # Criar tabelas e acrescentar colunas novas em bancos antigos
        Base.metadata.create_all(bind=self.engine)
        self._add_missing_columns()
        logger.info(f"Database initialized at {self.db_path}")

    @contextmanager
    def _add_missing_columns(self) -> None:
        """Migração leve: ALTER TABLE ADD COLUMN para colunas que ainda não existem."""
        from sqlalchemy import inspect, text
        insp = inspect(self.engine)
        with self.engine.begin() as conn:
            for table in Base.metadata.sorted_tables:
                if not insp.has_table(table.name):
                    continue
                have = {c["name"] for c in insp.get_columns(table.name)}
                for col in table.columns:
                    if col.name not in have and not col.primary_key:
                        ddl = col.type.compile(dialect=self.engine.dialect)
                        conn.execute(text(f'ALTER TABLE {table.name} ADD COLUMN {col.name} {ddl}'))
                        logger.info("Coluna adicionada: %s.%s", table.name, col.name)

    @contextmanager
    def get_session(self) -> Generator[Session, None, None]:
        """Context manager para sessão de banco."""
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            session.close()

    def get_session_sync(self) -> Session:
        """Retorna sessão síncrona (para uso fora de context manager)."""
        return self.SessionLocal()

    def close(self) -> None:
        """Fecha conexões."""
        if self.engine:
            self.engine.dispose()
            logger.info("Database connections closed")

    def backup(self, backup_path: str) -> None:
        """Cria backup do banco."""
        import shutil
        shutil.copy2(self.db_path, backup_path)
        logger.info(f"Database backed up to {backup_path}")

    def vacuum(self) -> None:
        """Otimiza banco (VACUUM)."""
        with self.get_session() as session:
            session.execute("VACUUM")
        logger.info("Database vacuumed")

    def get_table_counts(self) -> dict:
        """Retorna contagem de registros por tabela."""
        from sqlalchemy import text
        counts = {}
        with self.get_session() as session:
            for table in Base.metadata.tables.values():
                result = session.execute(text(f"SELECT COUNT(*) FROM {table.name}"))
                counts[table.name] = result.scalar()
        return counts


# Instância global (singleton pattern)
_db_manager: Optional[DatabaseManager] = None


def get_db_manager(db_path: str = "basketball.db", echo: bool = False) -> DatabaseManager:
    """Retorna instância singleton do gerenciador."""
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager(db_path, echo)
    return _db_manager


def init_db(db_path: str = "basketball.db", echo: bool = False) -> DatabaseManager:
    """Inicializa banco de dados (chamar no startup)."""
    global _db_manager
    _db_manager = DatabaseManager(db_path, echo)
    return _db_manager


def close_db() -> None:
    """Fecha conexão global."""
    global _db_manager
    if _db_manager:
        _db_manager.close()
        _db_manager = None


@contextmanager
def get_db_session() -> Generator[Session, None, None]:
    """Context manager conveniente usando instância global."""
    manager = get_db_manager()
    with manager.get_session() as session:
        yield session