"""Sistema de eventos da partida."""

from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, List
from datetime import datetime
import uuid


class TipoEvento(Enum):
    """Tipos de eventos que podem ocorrer na partida."""
    # Pontuação
    PONTO_2 = "ponto_2"
    PONTO_3 = "ponto_3"
    LANCE_LIVRE = "lance_livre"

    # Jogadas
    ASSISTENCIA = "assistencia"
    REBOTE_OFENSIVO = "rebote_ofensivo"
    REBOTE_DEFENSIVO = "rebote_defensivo"
    ROUBO = "roubo"
    TOCO = "toco"
    ERRO_ARREMESSO = "erro_arremesso"
    TURNOVER = "turnover"

    # Faltas
    FALTA_PESSOAL = "falta_pessoal"
    FALTA_TECNICA = "falta_tecnica"
    FALTA_ANTIDESPORTIVA = "falta_antidesportiva"

    # Substituições
    SUBSTITUICAO = "substituicao"

    # Lesões
    LESAO_LEVE = "lesao_leve"
    LESAO_GRAVE = "lesao_grave"

    # Tempo
    INICIO_QUARTO = "inicio_quarto"
    FIM_QUARTO = "fim_quarto"
    TEMPO_TECNICO = "tempo_tecnico"
    TEMPO_TV = "tempo_tv"

    # Fim de jogo
    FIM_PARTIDA = "fim_partida"
    PROLONGAMENTO = "prolongamento"


@dataclass
class Evento:
    """Representa um evento ocorrido na partida."""
    tipo: TipoEvento
    quarto: int
    tempo_restante: str  # Format: "MM:SS"
    time_id: str  # "A" or "B"
    jogador_id: Optional[str] = None  # ID do jogador envolvido
    jogador_nome: Optional[str] = None
    pontos: int = 0
    descricao: str = ""
    metadata: dict = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])

    def __str__(self) -> str:
        base = f"Q{self.quarto} {self.tempo_restante} | {self.time_id} | "
        if self.jogador_nome:
            base += f"{self.jogador_nome} | "
        base += f"{self.descricao}"
        if self.pontos > 0:
            base += f" (+{self.pontos})"
        return base


class GerenciadorEventos:
    """Gerencia o log de eventos da partida."""

    def __init__(self):
        self.eventos: List[Evento] = []
        self._callbacks: List[callable] = []

    def registrar(self, evento: Evento) -> None:
        self.eventos.append(evento)
        for callback in self._callbacks:
            callback(evento)

    def assinar(self, callback: callable) -> None:
        self._callbacks.append(callback)

    def obter_por_quarto(self, quarto: int) -> List[Evento]:
        return [e for e in self.eventos if e.quarto == quarto]

    def obter_por_time(self, time_id: str) -> List[Evento]:
        return [e for e in self.eventos if e.time_id == time_id]

    def obter_por_jogador(self, jogador_id: str) -> List[Evento]:
        return [e for e in self.eventos if e.jogador_id == jogador_id]

    def obter_pontuacao(self, time_id: str) -> int:
        return sum(e.pontos for e in self.eventos if e.time_id == time_id and e.pontos > 0)

    def obter_estatisticas_jogador(self, jogador_id: str) -> dict:
        stats = {
            "pontos": 0,
            "pts_2": 0,
            "pts_3": 0,
            "lances_livres": 0,
            "assistencias": 0,
            "rebotes_ofensivos": 0,
            "rebotes_defensivos": 0,
            "roubos": 0,
            "tocos": 0,
            "turnovers": 0,
            "faltas": 0,
            "minutos": 0,
        }

        for e in self.eventos:
            if e.jogador_id != jogador_id:
                continue

            if e.tipo == TipoEvento.PONTO_2:
                stats["pontos"] += 2
                stats["pts_2"] += 1
            elif e.tipo == TipoEvento.PONTO_3:
                stats["pontos"] += 3
                stats["pts_3"] += 1
            elif e.tipo == TipoEvento.LANCE_LIVRE:
                stats["pontos"] += 1
                stats["lances_livres"] += 1
            elif e.tipo == TipoEvento.ASSISTENCIA:
                stats["assistencias"] += 1
            elif e.tipo == TipoEvento.REBOTE_OFENSIVO:
                stats["rebotes_ofensivos"] += 1
            elif e.tipo == TipoEvento.REBOTE_DEFENSIVO:
                stats["rebotes_defensivos"] += 1
            elif e.tipo == TipoEvento.ROUBO:
                stats["roubos"] += 1
            elif e.tipo == TipoEvento.TOCO:
                stats["tocos"] += 1
            elif e.tipo == TipoEvento.TURNOVER:
                stats["turnovers"] += 1
            elif e.tipo in (TipoEvento.FALTA_PESSOAL, TipoEvento.FALTA_TECNICA, TipoEvento.FALTA_ANTIDESPORTIVA):
                stats["faltas"] += 1

        stats["rebotes"] = stats["rebotes_ofensivos"] + stats["rebotes_defensivos"]
        return stats

    def limpar(self) -> None:
        self.eventos.clear()