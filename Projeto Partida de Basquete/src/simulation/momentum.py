"""Sistema de Momentum/Psicologia do jogo - runs, clutch, confiança."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional
import random
import math


class MomentumEvent(Enum):
    """Eventos que afetam momentum."""
    MADE_SHOT = "made_shot"
    MISSED_SHOT = "missed_shot"
    THREE_POINTER = "three_pointer"
    DUNK = "dunk"
    BLOCK = "block"
    STEAL = "steal"
    TURNOVER = "turnover"
    FOUL = "foul"
    AND_ONE = "and_one"
    TIMEOUT = "timeout"
    SUBSTITUTION = "substitution"
    QUARTER_END = "quarter_end"
    RUN_START = "run_start"  # 6-0 run
    RUN_END = "run_end"


@dataclass
class PlayerMomentum:
    """Momentum individual do jogador."""
    player_id: str
    value: float = 0.0  # -1.0 a 1.0
    hot_streak: int = 0  # arremessos consecutivos convertidos
    cold_streak: int = 0  # arremessos consecutivos errados
    last_events: List[MomentumEvent] = field(default_factory=list)
    confidence: float = 0.5  # 0 a 1

    def update(self, event: MomentumEvent, success: bool = True) -> None:
        """Atualiza momentum baseado no evento."""
        self.last_events.append(event)
        if len(self.last_events) > 10:
            self.last_events.pop(0)

        if success:
            self.cold_streak = 0
            if event in (MomentumEvent.MADE_SHOT, MomentumEvent.THREE_POINTER,
                         MomentumEvent.DUNK, MomentumEvent.AND_ONE):
                self.hot_streak += 1
                boost = 0.08 + min(self.hot_streak * 0.02, 0.15)
                self.value = min(1.0, self.value + boost)
                self.confidence = min(1.0, self.confidence + 0.03)
        else:
            self.hot_streak = 0
            if event in (MomentumEvent.MISSED_SHOT, MomentumEvent.TURNOVER):
                self.cold_streak += 1
                penalty = 0.06 + min(self.cold_streak * 0.015, 0.12)
                self.value = max(-1.0, self.value - penalty)
                self.confidence = max(0.0, self.confidence - 0.025)

        # Decaimento natural
        self.value *= 0.95

    def get_shooting_modifier(self) -> float:
        """Modificador para probabilidade de arremesso (-0.1 a +0.15)."""
        base = self.value * 0.1
        hot_bonus = min(self.hot_streak * 0.015, 0.06) if self.hot_streak >= 3 else 0
        cold_penalty = min(self.cold_streak * 0.01, 0.05) if self.cold_streak >= 3 else 0
        return base + hot_bonus - cold_penalty


@dataclass
class TeamMomentum:
    """Momentum coletivo do time."""
    team_id: str
    value: float = 0.0  # -1.0 a 1.0
    current_run: int = 0  # pontos consecutivos sem resposta
    run_type: str = ""  # "scoring", "defensive"
    home_crowd: float = 0.0  # 0 a 1, energia da torcida
    timeouts_used: int = 0
    last_score_time: float = 0

    def update(self, event: MomentumEvent, points: int = 0,
               is_home: bool = False, time_remaining: float = 0) -> None:
        """Atualiza momentum do time."""
        if event == MomentumEvent.MADE_SHOT:
            self.current_run += points
            self.run_type = "scoring"
            boost = 0.05 * points
            if points == 3:
                boost += 0.03  # bonus pro 3
            self.value = min(1.0, self.value + boost)

            # Torcida em casa reage
            if is_home:
                self.home_crowd = min(1.0, self.home_crowd + 0.08)

        elif event in (MomentumEvent.MISSED_SHOT, MomentumEvent.TURNOVER):
            self.current_run = 0
            self.value = max(-1.0, self.value - 0.04)
            if is_home:
                self.home_crowd = max(0.0, self.home_crowd - 0.03)

        elif event == MomentumEvent.BLOCK:
            self.value = min(1.0, self.value + 0.07)
            if is_home:
                self.home_crowd = min(1.0, self.home_crowd + 0.12)

        elif event == MomentumEvent.STEAL:
            self.value = min(1.0, self.value + 0.06)
            if is_home:
                self.home_crowd = min(1.0, self.home_crowd + 0.10)

        elif event == MomentumEvent.TIMEOUT:
            # Timeout para o time adversário quebra momentum
            self.value *= 0.7
            self.current_run = 0
            if is_home:
                self.home_crowd *= 0.8

        elif event == MomentumEvent.QUARTER_END:
            # Reset parcial no fim do quarto
            self.value *= 0.6
            self.current_run = 0
            self.home_crowd *= 0.7

        # Decaimento natural por tempo
        decay = 0.985 ** (12 * 60 / max(1, time_remaining + 1)) if time_remaining > 0 else 0.985
        self.value *= decay
        self.home_crowd *= 0.995

    def is_on_run(self, threshold: int = 6) -> bool:
        """Verifica se o time está em run (ex: 6-0)."""
        return self.current_run >= threshold

    def get_team_modifier(self) -> float:
        """Modificador coletivo para todos os jogadores (-0.08 a +0.12)."""
        base = self.value * 0.08
        crowd = self.home_crowd * 0.04
        run_bonus = 0.04 if self.is_on_run() else 0
        return base + crowd + run_bonus


class MomentumSystem:
    """Sistema central de momentum da partida."""

    def __init__(self, home_team_id: str, away_team_id: str):
        self.home_momentum = TeamMomentum(home_team_id)
        self.away_momentum = TeamMomentum(away_team_id)
        self.player_momentum: Dict[str, PlayerMomentum] = {}
        self.game_events: List[tuple] = []  # (time, team_id, event, details)

    def get_player_momentum(self, player_id: str) -> PlayerMomentum:
        if player_id not in self.player_momentum:
            self.player_momentum[player_id] = PlayerMomentum(player_id)
        return self.player_momentum[player_id]

    def get_team_momentum(self, team_id: str) -> TeamMomentum:
        if team_id == self.home_momentum.team_id:
            return self.home_momentum
        return self.away_momentum

    def record_shot(self, player_id: str, team_id: str, made: bool,
                    points: int, shot_type: str, time_remaining: float,
                    is_home: bool) -> None:
        """Registra arremesso e atualiza momentum."""
        pm = self.get_player_momentum(player_id)
        tm = self.get_team_momentum(team_id)

        if made:
            event = MomentumEvent.MADE_SHOT
            if points == 3:
                event = MomentumEvent.THREE_POINTER
            elif shot_type == "dunk":
                event = MomentumEvent.DUNK

            pm.update(event, success=True)
            tm.update(event, points=points, is_home=is_home, time_remaining=time_remaining)

            # And-one
            # TODO: detect foul on made shot
        else:
            event = MomentumEvent.MISSED_SHOT
            pm.update(event, success=False)
            tm.update(event, is_home=is_home, time_remaining=time_remaining)

        self.game_events.append((time_remaining, team_id, event, points))

    def record_turnover(self, player_id: str, team_id: str,
                        is_home: bool, time_remaining: float) -> None:
        pm = self.get_player_momentum(player_id)
        tm = self.get_team_momentum(team_id)
        pm.update(MomentumEvent.TURNOVER, success=False)
        tm.update(MomentumEvent.TURNOVER, is_home=is_home, time_remaining=time_remaining)
        self.game_events.append((time_remaining, team_id, MomentumEvent.TURNOVER, 0))

    def record_defensive_play(self, player_id: str, team_id: str,
                               play_type: str, is_home: bool, time_remaining: float) -> None:
        """Registra jogada defensiva (block, steal)."""
        pm = self.get_player_momentum(player_id)
        tm = self.get_team_momentum(team_id)

        if play_type == "block":
            pm.update(MomentumEvent.BLOCK, success=True)
            tm.update(MomentumEvent.BLOCK, is_home=is_home, time_remaining=time_remaining)
        elif play_type == "steal":
            pm.update(MomentumEvent.STEAL, success=True)
            tm.update(MomentumEvent.STEAL, is_home=is_home, time_remaining=time_remaining)

    def record_timeout(self, team_id: str, is_home: bool, time_remaining: float) -> None:
        tm = self.get_team_momentum(team_id)
        tm.update(MomentumEvent.TIMEOUT, is_home=is_home, time_remaining=time_remaining)
        tm.timeouts_used += 1
        self.game_events.append((time_remaining, team_id, MomentumEvent.TIMEOUT, 0))

    def end_quarter(self, time_remaining: float) -> None:
        self.home_momentum.update(MomentumEvent.QUARTER_END, time_remaining=time_remaining)
        self.away_momentum.update(MomentumEvent.QUARTER_END, time_remaining=time_remaining)
        self.game_events.append((time_remaining, "both", MomentumEvent.QUARTER_END, 0))

    def get_combined_modifier(self, player_id: str, team_id: str, is_home: bool) -> float:
        """Retorna modificador combinado (player + team) para probabilidade."""
        pm = self.get_player_momentum(player_id)
        tm = self.get_team_momentum(team_id)
        return pm.get_shooting_modifier() + tm.get_team_modifier()

    def get_momentum_summary(self) -> dict:
        """Resumo para UI."""
        return {
            "home": {
                "team_value": round(self.home_momentum.value, 2),
                "current_run": self.home_momentum.current_run,
                "crowd_energy": round(self.home_momentum.home_crowd, 2),
                "on_run": self.home_momentum.is_on_run(),
            },
            "away": {
                "team_value": round(self.away_momentum.value, 2),
                "current_run": self.away_momentum.current_run,
                "crowd_energy": round(self.away_momentum.home_crowd, 2),
                "on_run": self.away_momentum.is_on_run(),
            },
            "players": {
                pid: {
                    "value": round(pm.value, 2),
                    "hot_streak": pm.hot_streak,
                    "cold_streak": pm.cold_streak,
                    "confidence": round(pm.confidence, 2),
                    "modifier": round(pm.get_shooting_modifier(), 3)
                }
                for pid, pm in self.player_momentum.items()
            }
        }