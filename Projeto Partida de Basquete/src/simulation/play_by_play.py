"""Motor de simulação play-by-play detalhado."""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Dict, Callable, Any
import random
import time
from datetime import datetime

from .physics import ShotPhysics, ShotContext, ShotType, ShotResult, ShotOutcome, ReboundPhysics
from .momentum import MomentumSystem, MomentumEvent
from src.jogador import Jogador, Posicao, StatusJogador, Armador, Ala, Pivo
from src.tecnico import Tecnico, EsquemaOfensivo, EsquemaDefensivo
from src.atributos import Atributo
from src.eventos import GerenciadorEventos, TipoEvento, Evento


class PlayType(Enum):
    """Tipos de posse de bola."""
    TRANSITION = "transition"        # Contra-ataque
    HALF_COURT = "half_court"        # Ataque posicional
    PICK_AND_ROLL = "pick_and_roll"
    ISO = "iso"
    POST_UP = "post_up"
    SPOT_UP = "spot_up"              # Catch & shoot
    CUT = "cut"
    OFF_SCREEN = "off_screen"
    HANDOFF = "handoff"
    PUTBACK = "putback"              # Rebote ofensivo imediato
    FREE_THROW = "free_throw"


class DefensiveAction(Enum):
    """Ações defensivas."""
    CONTEST = "contest"
    BLOCK_ATTEMPT = "block_attempt"
    STEAL_ATTEMPT = "steal_attempt"
    FOUL = "foul"
    GOOD_POSITION = "good_position"
    BLOWN_COVERAGE = "blown_coverage"


@dataclass
class PossessionResult:
    """Resultado de uma posse de bola."""
    play_type: PlayType
    shooter_id: Optional[str]
    shooter_name: str
    defender_id: Optional[str]
    defender_name: str
    shot_type: Optional[ShotType]
    shot_outcome: Optional[ShotOutcome]
    points_scored: int
    assist_id: Optional[str] = None
    rebound_id: Optional[str] = None
    rebound_type: str = ""  # "offensive", "defensive"
    turnover_type: str = ""
    foul_type: str = ""
    time_elapsed: float = 0
    description: str = ""
    momentum_events: List[MomentumEvent] = field(default_factory=list)


@dataclass
class GameState:
    """Estado atual da partida."""
    quarter: int = 1
    time_remaining: float = 720  # 12 min = 720 seg
    home_score: int = 0
    away_score: int = 0
    home_possession: bool = True
    shot_clock: float = 24.0

    # Faltas
    home_fouls: int = 0
    away_fouls: int = 0
    home_team_fouls: int = 0  # para bonus
    away_team_fouls: int = 0

    # Timeouts
    home_timeouts: int = 6
    away_timeouts: int = 6

    # Estatísticas
    home_possessions: int = 0
    away_possessions: int = 0
    total_plays: int = 0


class PlayByPlayEngine:
    """
    Motor de simulação play-by-play com física realista,
    momentum, fadiga, táticas e eventos detalhados.
    """

    # Duração média de posse por tipo (segundos)
    POSSESSION_TIME = {  # segundos (média NBA ~14,5s por posse)
        PlayType.TRANSITION: (4, 9),
        PlayType.HALF_COURT: (13, 22),
        PlayType.PICK_AND_ROLL: (11, 20),
        PlayType.ISO: (11, 21),
        PlayType.POST_UP: (11, 19),
        PlayType.SPOT_UP: (10, 18),
        PlayType.CUT: (8, 16),
        PlayType.OFF_SCREEN: (10, 18),
        PlayType.HANDOFF: (10, 18),
        PlayType.PUTBACK: (1, 3),
        PlayType.FREE_THROW: (0, 0),
    }

    # Probabilidade base de cada tipo de jogada por esquema
    PLAY_DISTRIBUTION = {
        EsquemaOfensivo.TRANSICAO: {
            PlayType.TRANSITION: 0.35,
            PlayType.HALF_COURT: 0.25,
            PlayType.PICK_AND_ROLL: 0.15,
            PlayType.SPOT_UP: 0.10,
            PlayType.CUT: 0.05,
            PlayType.ISO: 0.05,
            PlayType.POST_UP: 0.03,
            PlayType.HANDOFF: 0.02,
        },
        EsquemaOfensivo.PICK_AND_ROLL: {
            PlayType.PICK_AND_ROLL: 0.40,
            PlayType.HALF_COURT: 0.20,
            PlayType.SPOT_UP: 0.15,
            PlayType.ISO: 0.10,
            PlayType.CUT: 0.05,
            PlayType.HANDOFF: 0.05,
            PlayType.TRANSITION: 0.03,
            PlayType.POST_UP: 0.02,
        },
        EsquemaOfensivo.ISO: {
            PlayType.ISO: 0.45,
            PlayType.PICK_AND_ROLL: 0.15,
            PlayType.HALF_COURT: 0.15,
            PlayType.SPOT_UP: 0.10,
            PlayType.POST_UP: 0.08,
            PlayType.CUT: 0.04,
            PlayType.HANDOFF: 0.03,
        },
        EsquemaOfensivo.POST_UP: {
            PlayType.POST_UP: 0.40,
            PlayType.PICK_AND_ROLL: 0.15,
            PlayType.HALF_COURT: 0.15,
            PlayType.ISO: 0.10,
            PlayType.SPOT_UP: 0.08,
            PlayType.CUT: 0.07,
            PlayType.HANDOFF: 0.05,
        },
        EsquemaOfensivo.MOTION: {
            PlayType.HALF_COURT: 0.30,
            PlayType.PICK_AND_ROLL: 0.20,
            PlayType.SPOT_UP: 0.15,
            PlayType.CUT: 0.12,
            PlayType.OFF_SCREEN: 0.10,
            PlayType.HANDOFF: 0.08,
            PlayType.ISO: 0.03,
            PlayType.POST_UP: 0.02,
        },
        EsquemaOfensivo.TRIANGLE: {
            PlayType.HALF_COURT: 0.25,
            PlayType.POST_UP: 0.20,
            PlayType.OFF_SCREEN: 0.18,
            PlayType.CUT: 0.15,
            PlayType.PICK_AND_ROLL: 0.10,
            PlayType.SPOT_UP: 0.07,
            PlayType.HANDOFF: 0.05,
        },
    }

    # Probabilidade de a cesta ser assistida por tipo de jogada (NBA: ~60% das cestas)
    ASSIST_CHANCE = {
        PlayType.PICK_AND_ROLL: 0.75, PlayType.HALF_COURT: 0.72, PlayType.SPOT_UP: 0.95,
        PlayType.CUT: 0.95, PlayType.HANDOFF: 0.85, PlayType.TRANSITION: 0.6,
        PlayType.POST_UP: 0.4, PlayType.ISO: 0.08, PlayType.OFF_SCREEN: 0.95,
    }

    def __init__(self, home_coach: Tecnico, away_coach: Tecnico,
                 home_court: bool = True, callbacks: Optional[Dict[str, Callable]] = None,
                 quarter_length: int = 12, overtime_length: int = 5,
                 enable_injuries: bool = True, injury_rate: float = 1.0):
        self.quarter_seconds = max(1, int(quarter_length)) * 60
        self.overtime_seconds = max(1, int(overtime_length)) * 60
        self.enable_injuries = enable_injuries
        self.injury_rate = injury_rate
        self.injuries: List[Dict[str, Any]] = []
        self._second_chance = False
        self._secs: Dict[int, float] = {}
        self._targets: Dict[int, float] = {}
        self._manual_until: Dict[int, float] = {}
        self._starters: Dict[int, List[Jogador]] = {}
        self._started = False
        self._finished = False
        self._result: Optional[dict] = None
        self._quarter_scores: List[Dict[str, int]] = []
        self._quarter_base = (0, 0)
        self.plays: List[Dict[str, Any]] = []
        self.home = home_coach
        self.away = away_coach
        self.home_court = home_court
        self.callbacks = callbacks or {}

        self.state = GameState()
        self.momentum = MomentumSystem(home_coach.nome, away_coach.nome)
        self.event_log = GerenciadorEventos()

        # Configurar callbacks de eventos
        self.event_log.assinar(self._on_event)

        # Zerar stats
        home_coach.zerar_stats_jogo()
        away_coach.zerar_stats_jogo()

        # Iniciar titulares em quadra
        for j in home_coach.titulares:
            j.entrar_quadra()
        for j in away_coach.titulares:
            j.entrar_quadra()

    def _on_event(self, evento: Evento) -> None:
        """Callback interno para eventos."""
        if "on_event" in self.callbacks:
            self.callbacks["on_event"](evento)

    def _emit(self, event_type: str, data: dict) -> None:
        """Emite evento para callbacks externos."""
        if event_type in self.callbacks:
            self.callbacks[event_type](data)

    # ==================== API PASSO A PASSO ====================

    @property
    def is_finished(self) -> bool:
        return self._finished

    @property
    def result(self) -> Optional[dict]:
        return self._result

    def start(self) -> None:
        """Inicia a partida (salto inicial e 1º quarto). Idempotente."""
        if self._started:
            return
        self._started = True
        self._emit("game_start", {"home": self.home.nome, "away": self.away.nome})
        self._tipoff()
        self._begin_period(1)

    def _begin_period(self, quarter: int) -> None:
        self.state.quarter = quarter
        self.state.time_remaining = self.quarter_seconds if quarter <= 4 else self.overtime_seconds
        self.state.shot_clock = 24.0
        self._quarter_base = (self.state.home_score, self.state.away_score)
        self.state.home_team_fouls = self.state.away_team_fouls = 0
        if quarter in (1, 3):
            for coach in (self.home, self.away):
                self._bring_starters(coach)
        if quarter <= 4:
            self._emit("quarter_start", {"quarter": quarter})
        else:
            for j in self.home.todos_jogadores + self.away.todos_jogadores:
                j.recuperar_fadiga(10)
            self._emit("overtime_start", {"overtime": quarter - 4})

    def _end_period(self) -> None:
        q = self.state.quarter
        self._quarter_scores.append({
            "quarter": q,
            "home": self.state.home_score - self._quarter_base[0],
            "away": self.state.away_score - self._quarter_base[1],
        })
        if q <= 4:
            self.home.processar_fim_quarto()
            self.away.processar_fim_quarto()
            self.momentum.end_quarter(self.state.time_remaining)
            self._emit("quarter_end", {"quarter": q, "score": self._get_score()})
        else:
            self._emit("overtime_end", {"score": self._get_score()})

        if q >= 4 and self.state.home_score != self.state.away_score:
            self._finish()
        else:
            self._begin_period(q + 1)

    def step(self) -> Optional[Dict[str, Any]]:
        """Simula uma posse de bola e retorna um dicionário descrevendo a jogada.

        Retorna None quando a partida já terminou.
        """
        if self._finished:
            return None
        self.start()

        self._rotation()
        play_type = self._choose_play_type()
        offense_home = self.state.home_possession
        result = self._simulate_possession(play_type)

        self.state.time_remaining = max(0.0, self.state.time_remaining - result.time_elapsed)
        self.state.shot_clock = 24.0
        self.state.total_plays += 1
        if offense_home:
            self.state.home_possessions += 1
        else:
            self.state.away_possessions += 1
        if not self._second_chance:
            self.state.home_possession = not self.state.home_possession

        # Minutos, +/- e descanso do banco
        diff = result.points_scored if offense_home else -result.points_scored
        for coach, sign in ((self.home, 1), (self.away, -1)):
            on_court = set(id(j) for j in coach.titulares)
            for j in coach.todos_jogadores:
                if id(j) in on_court:
                    j.adicionar_minutos(result.time_elapsed / 60)
                    self._secs[id(j)] = self._secs.get(id(j), 0.0) + result.time_elapsed
                    # desgaste em quadra conforme a resistência
                    gain = result.time_elapsed / 14 * 0.55 * (1.45 - j.get_habilidade(Atributo.RESISTENCIA) / 100)
                    if random.random() < gain % 1:
                        gain += 1
                    if int(gain):
                        j.adicionar_fadiga(int(gain))
                    if diff:
                        j.ajustar_plus_minus(diff * sign)
                else:
                    j.recuperar_fadiga(2 if result.time_elapsed > 5 else 1)

        injury = self._check_injuries(result)
        play = self._play_to_dict(result, offense_home)
        if injury:
            play["injury"] = injury
            play["description"] += f" — {injury['player']} se lesionou ({injury['label']})."
        self.plays.append(play)
        self._emit("play", play)

        if self.state.time_remaining <= 0:
            self._end_period()
        return play

    def _play_to_dict(self, r: PossessionResult, offense_home: bool) -> Dict[str, Any]:
        outcome = r.shot_outcome
        hm = self.momentum.home_momentum.value
        am = self.momentum.away_momentum.value
        return {
            "index": len(self.plays),
            "quarter": self.state.quarter,
            "clock": self._format_time(self.state.time_remaining),
            "time_remaining": round(self.state.time_remaining, 1),
            "home_score": self.state.home_score,
            "away_score": self.state.away_score,
            "offense_home": offense_home,
            "play_type": r.play_type.value,
            "shooter": r.shooter_name if r.shooter_id else None,
            "defender": r.defender_id,
            "assist": r.assist_id,
            "shot_type": r.shot_type.value if r.shot_type else None,
            "made": bool(outcome.made) if outcome else False,
            "blocked": bool(outcome and outcome.result == ShotResult.BLOCKED),
            "points": r.points_scored,
            "x": round(outcome.x_coord, 2) if outcome else None,
            "y": round(outcome.y_coord, 2) if outcome else None,
            "rebound": r.rebound_id,
            "rebound_type": r.rebound_type,
            "turnover": r.turnover_type or None,
            "foul": r.foul_type or None,
            "description": r.description,
            "momentum": round(max(-1.0, min(1.0, (hm - am) / 2)), 3),
        }

    def simulate_to_end_of_quarter(self) -> List[Dict[str, Any]]:
        """Simula até o fim do período atual."""
        plays = []
        q = self.state.quarter if self._started else 1
        while not self._finished:
            plays.append(self.step())
            if self.state.quarter != q:
                break
        return plays

    def simulate_game(self) -> dict:
        """Simula partida completa."""
        self.start()
        while not self._finished:
            self.step()
        return self._result

    def _finish(self) -> None:
        self._finished = True
        winner = self.home if self.state.home_score > self.state.away_score else self.away
        loser = self.away if winner == self.home else self.home
        winner.registrar_vitoria()
        loser.registrar_derrota()

        all_players = self.home.todos_jogadores + self.away.todos_jogadores
        mvp = max(all_players, key=lambda p: (p.stats.pontos, p.stats.rebotes + p.stats.assistencias))

        self._result = {
            "home_score": self.state.home_score,
            "away_score": self.state.away_score,
            "winner": winner.nome,
            "mvp": mvp.nome,
            "mvp_points": mvp.stats.pontos,
            "quarters": self._get_quarter_scores(),
            "stats": self._get_final_stats(),
            "momentum_summary": self.momentum.get_momentum_summary(),
            "play_by_play": self._get_play_by_play_summary(),
            "plays": list(self.plays),
            "injuries": list(self.injuries),
        }
        self._emit("game_end", self._result)

    # ==================== AÇÕES DO TÉCNICO ====================

    def call_timeout(self, home: bool) -> bool:
        """Pede tempo: recupera fadiga dos titulares e esfria a corrida adversária."""
        coach = self.home if home else self.away
        attr = "home_timeouts" if home else "away_timeouts"
        if getattr(self.state, attr) <= 0 or self._finished:
            return False
        setattr(self.state, attr, getattr(self.state, attr) - 1)
        coach.solicitar_tempo()
        for j in coach.titulares:
            j.recuperar_fadiga(8)
        self.momentum.record_timeout(coach.nome, home, self.state.time_remaining)
        self._emit("timeout", {"home": home, "remaining": getattr(self.state, attr)})
        return True

    def substitute(self, home: bool, player_out: str, player_in: str) -> bool:
        """Substituição manual por nome de jogador."""
        coach = self.home if home else self.away
        sai = self._find_player_by_id(coach, player_out)
        entra = self._find_player_by_id(coach, player_in)
        if not sai or not entra:
            return False
        try:
            ok = coach.substituir(sai, entra)
        except ValueError:
            return False
        if ok:
            self._manual_until[id(coach)] = self._elapsed() + 180  # respeita a escolha do técnico por 3 min
            self._emit("substitution", {"home": home, "out": player_out, "in": player_in})
        return bool(ok)



    # ==================== POSSE DE BOLA (modelo calibrado NBA) ====================

    # Mistura de zonas (garrafão, meia distância, três) por tipo de jogada
    ZONE_MIX = {
        PlayType.TRANSITION: (0.62, 0.08, 0.30),
        PlayType.HALF_COURT: (0.30, 0.24, 0.46),
        PlayType.PICK_AND_ROLL: (0.38, 0.27, 0.35),
        PlayType.ISO: (0.32, 0.38, 0.30),
        PlayType.POST_UP: (0.72, 0.28, 0.0),
        PlayType.SPOT_UP: (0.05, 0.12, 0.83),
        PlayType.CUT: (0.95, 0.05, 0.0),
        PlayType.OFF_SCREEN: (0.0, 0.38, 0.62),
        PlayType.HANDOFF: (0.30, 0.28, 0.42),
        PlayType.PUTBACK: (1.0, 0.0, 0.0),
    }
    SHOOTING_FOUL = {ShotType.LAYUP: 0.25, ShotType.DUNK: 0.17, ShotType.MID_RANGE: 0.07,
                     ShotType.THREE_POINT: 0.022}
    BONUS_FOULS = 5  # a partir da 5ª falta coletiva no quarto: 2 lances livres

    @staticmethod
    def _rim_skill(j: Jogador) -> float:
        return 0.7 * j.get_habilidade_efetiva(Atributo.LAYUP) + 0.3 * j.get_habilidade_efetiva(Atributo.FORCA)

    @staticmethod
    def _offense_rating(j: Jogador) -> float:
        return (j.get_habilidade_efetiva(Atributo.ARREMESSO_2) + j.get_habilidade_efetiva(Atributo.ARREMESSO_3)
                + j.get_habilidade_efetiva(Atributo.LAYUP) + j.get_habilidade_efetiva(Atributo.MANEJO)) / 4

    def _zone_skill(self, j: Jogador, zone: str) -> float:
        if zone == "three":
            return j.get_habilidade_efetiva(Atributo.ARREMESSO_3)
        if zone == "mid":
            return j.get_habilidade_efetiva(Atributo.ARREMESSO_2)
        return self._rim_skill(j)

    def _possession_time(self, play_type: PlayType, offense: Tecnico) -> float:
        lo, hi = self.POSSESSION_TIME.get(play_type, (12, 20))
        pace = 1.06 - (offense.tatica.ritmo - 50) / 250
        t = random.uniform(lo, hi) * pace
        if self._second_chance:
            t *= 0.55  # rebote ofensivo: relógio de 14s
        return min(t, self.state.time_remaining)

    def _choose_zone(self, play_type: PlayType, offense: Tecnico) -> str:
        rim, mid, three = self.ZONE_MIX.get(play_type, self.ZONE_MIX[PlayType.HALF_COURT])
        three *= offense.tatica.arremessos_3 / 40 * 1.3
        rim *= offense.tatica.ataque_interior / 45
        # quinteto sem chutadores arremessa menos de três
        avg3 = sum(j.get_habilidade_efetiva(Atributo.ARREMESSO_3) for j in offense.titulares) / max(1, len(offense.titulares))
        three *= max(0.4, (avg3 - 30) / 38)
        return random.choices(["rim", "mid", "three"], weights=[rim, mid, three])[0]

    def _choose_shooter(self, offense: Tecnico, zone: str) -> Optional[Jogador]:
        """Quem arremessa: uso (estrelas chutam mais) x aptidão para a zona x cansaço."""
        cands = [j for j in offense.titulares if j.pode_jogar]
        if not cands:
            return None
        exp = {"three": 1.8, "mid": 0.9, "rim": 1.1}[zone]
        weights = []
        for j in cands:
            usage = (self._offense_rating(j) / 70) ** 0.6
            fit = max(0.03, (self._zone_skill(j, zone) - 30) / 40) ** exp
            weights.append(usage * fit * (1 - j.fadiga / 200))
        return random.choices(cands, weights=weights)[0]

    def _build_shot(self, zone: str, play_type: PlayType, shooter: Jogador, defender: Optional[Jogador],
                    offense: Tecnico, defense: Tecnico):
        pressure = (defense.tatica.pressao_defensiva - 50) / 300
        if zone == "three":
            shot_type = ShotType.THREE_POINT
            dist = random.uniform(22, 26.5) if random.random() < 0.9 else random.uniform(26.5, 31)
            d_skill = defender.get_habilidade_efetiva(Atributo.PERIMETRO) if defender else 50
            contested = random.random() < 0.42 + (d_skill - 65) / 250 + pressure - (0.15 if play_type == PlayType.SPOT_UP else 0)
            skill = shooter.get_habilidade_efetiva(Atributo.ARREMESSO_3)
        elif zone == "mid":
            shot_type = ShotType.MID_RANGE
            dist = random.uniform(8, 21)
            d_skill = defender.get_habilidade_efetiva(Atributo.PERIMETRO) if defender else 50
            contested = random.random() < 0.55 + (d_skill - 65) / 250 + pressure
            skill = shooter.get_habilidade_efetiva(Atributo.ARREMESSO_2)
        else:
            d_skill = (0.6 * defender.get_habilidade_efetiva(Atributo.INTERIOR)
                       + 0.4 * defender.get_habilidade_efetiva(Atributo.TOCO)) if defender else 50
            dunk_p = (shooter.get_habilidade_efetiva(Atributo.SALTO) - 45) / 160 + (shooter.altura - 196) / 90
            if play_type in (PlayType.TRANSITION, PlayType.CUT, PlayType.PUTBACK):
                dunk_p += 0.12
            if random.random() < max(0.02, min(0.55, dunk_p)):
                shot_type, dist = ShotType.DUNK, random.uniform(0.5, 2)
                skill = 0.5 * shooter.get_habilidade_efetiva(Atributo.SALTO) + 0.5 * self._rim_skill(shooter)
            else:
                shot_type, dist = ShotType.LAYUP, random.uniform(1, 7)
                skill = self._rim_skill(shooter)
            open_bonus = 0.25 if play_type in (PlayType.TRANSITION, PlayType.CUT) else 0
            contested = random.random() < 0.55 + (d_skill - 65) / 250 + pressure - open_bonus
        ctx = self._create_shot_context(
            shooter, defender, shot_type, dist, is_contested=contested,
            is_catch_and_shoot=play_type in (PlayType.SPOT_UP, PlayType.OFF_SCREEN, PlayType.CUT, PlayType.TRANSITION),
            is_off_dribble=play_type in (PlayType.ISO, PlayType.PICK_AND_ROLL, PlayType.HANDOFF),
            offense=offense, defense=defense)
        ctx.distance_feet = dist
        ctx.shooter_skill = skill
        ctx.defender_skill = d_skill
        return shot_type, ctx

    def _ft_pct(self, j: Jogador) -> float:
        touch = 0.6 * j.get_habilidade(Atributo.ARREMESSO_2) + 0.4 * j.get_habilidade(Atributo.ARREMESSO_3)
        return 0.755 + 0.0050 * (touch - 70)

    def _team_fouls(self, defense_is_home: bool) -> int:
        return self.state.home_team_fouls if defense_is_home else self.state.away_team_fouls

    def _commit_foul(self, fouler: Jogador, defense_is_home: bool) -> None:
        fouler.adicionar_falta()
        if defense_is_home:
            self.state.home_fouls += 1
            self.state.home_team_fouls += 1
        else:
            self.state.away_fouls += 1
            self.state.away_team_fouls += 1

    def _simulate_possession(self, play_type: PlayType) -> PossessionResult:
        """Simula uma posse de bola completa."""
        offense = self.home if self.state.home_possession else self.away
        defense = self.away if self.state.home_possession else self.home
        is_home = self.state.home_possession
        time_elapsed = self._possession_time(play_type, offense)
        self._second_chance = False

        handler = offense.escolher_passador()
        if handler is None:
            return self._empty_possession(play_type, time_elapsed)

        # Fim de jogo: quem perde de 3 a 8 faz falta para parar o relógio
        lead = (self.state.home_score - self.state.away_score) * (1 if is_home else -1)
        late_game = self.state.quarter >= 4 and self.state.time_remaining <= 60
        if late_game and 3 <= lead <= 8 and random.random() < 0.8:
            def_players = [j for j in defense.titulares if j.pode_jogar]
            on_court = [j for j in offense.titulares if j.pode_jogar]
            if def_players and on_court:
                fouler = random.choice(def_players)
                self._commit_foul(fouler, not is_home)
                fouled = random.choice(on_court)
                return self._free_throw_trip(fouled, fouler, 2, play_type, min(self.state.time_remaining, random.uniform(2, 6)),
                                             offense, defense, is_home, "intentional")
        if late_game and -3 <= lead <= 2:  # posse decisiva: gasta o relógio
            time_elapsed = min(self.state.time_remaining, max(time_elapsed, min(22, self.state.time_remaining - 1)))

        # Erro de ataque / roubo
        tov = self._try_turnover(handler, defense, is_home, play_type, time_elapsed)
        if tov is not None:
            return tov

        # Falta comum (sem arremesso): no bônus vira 2 lances livres
        if random.random() < 0.07 + (defense.tatica.pressao_defensiva - 50) / 1000:
            def_players = [j for j in defense.titulares if j.pode_jogar]
            if def_players:
                fouler = random.choice(def_players)
                self._commit_foul(fouler, not is_home)
                if self._team_fouls(not is_home) >= self.BONUS_FOULS:
                    fouled = self._choose_shooter(offense, "rim") or handler
                    return self._free_throw_trip(fouled, fouler, 2, play_type, time_elapsed * 0.6,
                                                 offense, defense, is_home, "bonus")

        zone = self._choose_zone(play_type, offense)
        if late_game and lead == -3:
            zone = "three"  # precisa da bola de três para empatar
        shooter = self._choose_shooter(offense, zone) or handler
        passer = offense.escolher_passador(excluir=shooter)
        defender = defense.escolher_defensor(shooter)
        shot_type, ctx = self._build_shot(zone, play_type, shooter, defender, offense, defense)

        # Falta no arremesso (com chance de cesta e falta)
        if defender and random.random() < self.SHOOTING_FOUL[shot_type]:
            return self._shooting_foul(shooter, defender, offense, defense, shot_type, play_type,
                                       time_elapsed, is_home, ctx)

        outcome = ShotPhysics.simulate_shot(ctx, self._get_player_attrs(shooter),
                                            self._get_player_attrs(defender) if defender else None)
        result = self._process_shot_result(play_type, shooter, passer, defender, outcome,
                                           offense, defense, is_home, time_elapsed, shot_type)

        if not outcome.made:
            rebounder, offensive = self._simulate_rebound(offense, defense, shot_type)
            result.rebound_id = rebounder.nome if rebounder else None
            result.rebound_type = "offensive" if offensive else "defensive"
            if offensive and rebounder and random.random() < 0.42 and not late_game:
                result = self._putback(result, rebounder, offense, defense, is_home)
            elif offensive:
                self._second_chance = True

        self.momentum.record_shot(shooter.nome, offense.nome, outcome.made, outcome.points if outcome.made else 0,
                                  shot_type.value, self.state.time_remaining, is_home)
        return result

    def _putback(self, result: PossessionResult, player: Jogador, offense: Tecnico, defense: Tecnico,
                 is_home: bool) -> PossessionResult:
        """Rebote ofensivo com finalização imediata."""
        defender = defense.escolher_defensor(player)
        shot_type, ctx = self._build_shot("rim", PlayType.PUTBACK, player, defender, offense, defense)
        ctx.is_contested = random.random() < 0.6
        out = ShotPhysics.simulate_shot(ctx, self._get_player_attrs(player), None)
        player.registrar_arremesso_2(out.made)
        if out.made:
            result.points_scored += out.points
            result.shot_outcome = out
            self._add_score(out.points, is_home)
            self._record_score_event(player, out.points, is_home)
            result.description += f" {player.nome} pega o rebote e põe para dentro!"
            result.rebound_type = "offensive"
        else:
            reb, off = self._simulate_rebound(offense, defense, ShotType.LAYUP)
            result.rebound_type = "offensive" if off else "defensive"
            result.rebound_id = reb.nome if reb else result.rebound_id
            result.description += f" {player.nome} tenta o rebote ofensivo e erra."
            if off:
                self._second_chance = True
        return result

    def _simulate_rebound(self, offense: Tecnico, defense: Tecnico, shot_type: ShotType):
        """Disputa de rebote: ~24% ofensivos na NBA; quem pega depende de altura e habilidade."""
        off_p = [j for j in offense.titulares if j.pode_jogar] or list(offense.titulares)
        def_p = [j for j in defense.titulares if j.pode_jogar] or list(defense.titulares)
        if not off_p or not def_p:
            return None, False
        avg = lambda ps, a: sum(j.get_habilidade_efetiva(a) + (j.altura - 200) * 0.6 for j in ps) / len(ps)
        p_off = 0.245 + (avg(off_p, Atributo.REBOTE_OFENSIVO) - avg(def_p, Atributo.REBOTE_DEFENSIVO)) / 260
        p_off += (offense.tatica.rebote_ofensivo - 50) / 600
        if shot_type == ShotType.THREE_POINT:
            p_off += 0.02  # rebotes longos
        offensive = random.random() < max(0.10, min(0.40, p_off))
        if random.random() < 0.10:  # rebote coletivo (bola na linha de fundo, etc.)
            return None, offensive
        pool = off_p if offensive else def_p
        attr = Atributo.REBOTE_OFENSIVO if offensive else Atributo.REBOTE_DEFENSIVO
        weights = [max(1.0, j.get_habilidade_efetiva(attr) - 30 + (j.altura - 180) * 0.9) ** 1.6 for j in pool]
        player = random.choices(pool, weights=weights)[0]
        if offensive:
            player.registrar_rebote_ofensivo()
        else:
            player.registrar_rebote_defensivo()
        return player, offensive

    def _free_throw_trip(self, shooter: Jogador, fouler: Optional[Jogador], n: int, play_type: PlayType,
                         time_elapsed: float, offense: Tecnico, defense: Tecnico, is_home: bool,
                         foul_type: str, and_one_points: int = 0) -> PossessionResult:
        pct = self._ft_pct(shooter)
        pct *= 1 - shooter.fadiga / 100 * 0.05
        pct += self.momentum.get_combined_modifier(shooter.nome, offense.nome, is_home) * 0.02
        pct = max(0.35, min(0.95, pct))
        made, last_made = 0, True
        for _ in range(n):
            last_made = random.random() < pct
            shooter.registrar_lance_livre(last_made)
            if last_made:
                made += 1
                self._add_score(1, is_home)
                self._record_score_event(shooter, 1, is_home)
        total = made + and_one_points
        team = "Casa" if is_home else "Fora"
        who = f"Falta de {fouler.nome}: " if fouler else ""
        if and_one_points:
            desc = (f"Q{self.state.quarter} {self._format_time(self.state.time_remaining)} {team} - "
                    f"{shooter.nome} converte com falta de {fouler.nome}! " + ("E o lance livre também." if made else "Mas erra o lance livre."))
        else:
            desc = (f"Q{self.state.quarter} {self._format_time(self.state.time_remaining)} {team} - "
                    f"{who}{shooter.nome} converte {made}/{n} lances livres")
        outcome = ShotOutcome(result=ShotResult.MADE if total else ShotResult.MISSED_SHORT, made=total > 0,
                              points=total, x_coord=0, y_coord=19, release_height=7, arc_height=14,
                              entry_angle=45, spin_rate=140, description=desc)
        res = PossessionResult(
            play_type=play_type, shooter_id=shooter.nome, shooter_name=shooter.nome,
            defender_id=fouler.nome if fouler else None, defender_name=fouler.nome if fouler else "N/A",
            shot_type=ShotType.FREE_THROW, shot_outcome=outcome, points_scored=total,
            foul_type=foul_type, time_elapsed=time_elapsed, description=desc)
        if not last_made:  # rebote do último lance livre (quase sempre da defesa)
            off_p = [j for j in offense.titulares if j.pode_jogar]
            def_p = [j for j in defense.titulares if j.pode_jogar]
            offensive = bool(off_p) and random.random() < 0.13
            pool = off_p if offensive else def_p
            if pool:
                r = max(pool, key=lambda j: j.altura + random.uniform(0, 25))
                (r.registrar_rebote_ofensivo if offensive else r.registrar_rebote_defensivo)()
                res.rebound_id, res.rebound_type = r.nome, "offensive" if offensive else "defensive"
                self._second_chance = offensive
        return res

    def _shooting_foul(self, shooter: Jogador, defender: Jogador, offense: Tecnico, defense: Tecnico,
                       shot_type: ShotType, play_type: PlayType, time_elapsed: float,
                       is_home: bool, ctx: Optional[ShotContext] = None) -> PossessionResult:
        self._commit_foul(defender, not is_home)
        if ctx is not None:
            ctx.is_contested = True
            and_one = random.random() < ShotPhysics.calculate_make_probability(ctx) * 0.55
        else:
            and_one = False
        if and_one:
            pts = 3 if shot_type == ShotType.THREE_POINT else 2
            (shooter.registrar_arremesso_3 if pts == 3 else shooter.registrar_arremesso_2)(True)
            self._add_score(pts, is_home)
            self._record_score_event(shooter, pts, is_home)
            passer = offense.escolher_passador(excluir=shooter)
            assist = None
            if passer and random.random() < self.ASSIST_CHANCE.get(play_type, 0) * 0.8:
                passer.registrar_assistencia()
                assist = passer.nome
            res = self._free_throw_trip(shooter, defender, 1, play_type, time_elapsed, offense, defense,
                                        is_home, "and_one", and_one_points=pts)
            res.assist_id = assist
            x, y = ShotPhysics._get_shot_coordinates(shot_type, ctx.distance_feet)
            res.shot_outcome.x_coord, res.shot_outcome.y_coord = x, y
            res.shot_type = shot_type
            return res
        n = 3 if shot_type == ShotType.THREE_POINT else 2
        return self._free_throw_trip(shooter, defender, n, play_type, time_elapsed, offense, defense,
                                     is_home, "shooting")

    def _try_turnover(self, handler: Jogador, defense: Tecnico, is_home: bool,
                      play_type: PlayType, time_elapsed: float) -> Optional[PossessionResult]:
        """~13,5% das posses terminam em erro; ~55% delas são roubos e ~10% faltas de ataque."""
        offense = self.home if is_home else self.away
        on_court = [j for j in offense.titulares if j.pode_jogar]
        if on_court and random.random() < 0.45:  # erro de outro jogador (passe, pé, 3 segundos...)
            handler = random.choices(on_court, weights=[(self._offense_rating(j) / 70) ** 2 for j in on_court])[0]
        defs = [j for j in defense.titulares if j.pode_jogar]
        defender = (random.choices(defs, weights=[max(1, j.get_habilidade_efetiva(Atributo.ROUBO) - 30) ** 1.5 for j in defs])[0]
                    if defs else None)
        manejo = handler.get_habilidade_efetiva(Atributo.MANEJO)
        roubo = sum(j.get_habilidade_efetiva(Atributo.ROUBO) for j in defs) / len(defs) if defs else 55
        chance = 0.104 + (roubo - 55) / 450 - (manejo - 65) / 600 + (defense.tatica.pressao_defensiva - 50) / 800
        if random.random() >= max(0.07, min(0.22, chance)):
            return None
        handler.registrar_turnover()
        if random.random() < 0.10:  # falta de ataque
            handler.adicionar_falta()
            team = "Casa" if is_home else "Fora"
            return PossessionResult(
                play_type=play_type, shooter_id=handler.nome, shooter_name=handler.nome, defender_id=None,
                defender_name="N/A", shot_type=None, shot_outcome=None, points_scored=0,
                turnover_type="offensive_foul", foul_type="offensive",
                time_elapsed=min(time_elapsed, random.uniform(4, 14)),
                description=(f"Q{self.state.quarter} {self._format_time(self.state.time_remaining)} {team} - "
                             f"Falta de ataque de {handler.nome}"))
        steal = defender is not None and random.random() < 0.61
        self.momentum.record_turnover(handler.nome, offense.nome, is_home, self.state.time_remaining)
        if steal:
            defender.registrar_roubo()
            self.momentum.record_defensive_play(defender.nome, defense.nome, "steal", not is_home,
                                                self.state.time_remaining)
        team = "Casa" if is_home else "Fora"
        desc = (f"Q{self.state.quarter} {self._format_time(self.state.time_remaining)} {team} - "
                + (f"{defender.nome} rouba a bola de {handler.nome}!" if steal else f"Erro de {handler.nome}"))
        return PossessionResult(
            play_type=play_type, shooter_id=handler.nome, shooter_name=handler.nome,
            defender_id=defender.nome if defender else None,
            defender_name=defender.nome if defender else "N/A", shot_type=None, shot_outcome=None,
            points_scored=0, turnover_type="steal" if steal else "error",
            time_elapsed=min(time_elapsed, random.uniform(4, 14)), description=desc,
        )

    def _choose_play_type(self) -> PlayType:
        """Escolhe tipo de jogada baseado no esquema ofensivo."""
        offense = self.home if self.state.home_possession else self.away
        esquema = offense.tatica.esquema_ofensivo

        # Ajustar por situação de jogo
        dist = self.PLAY_DISTRIBUTION.get(esquema, self.PLAY_DISTRIBUTION[EsquemaOfensivo.MOTION]).copy()

        # Fim de jogo / shot clock baixo -> mais ISO/transition
        if self.state.shot_clock < 8:
            dist[PlayType.ISO] = dist.get(PlayType.ISO, 0) + 0.2
            dist[PlayType.TRANSITION] = dist.get(PlayType.TRANSITION, 0) + 0.1

        # Diferença grande no placar -> mais transition se perdendo
        score_diff = self.state.home_score - self.state.away_score
        if self.state.home_possession and score_diff < -10:
            dist[PlayType.TRANSITION] = dist.get(PlayType.TRANSITION, 0) + 0.15
        elif not self.state.home_possession and score_diff > 10:
            dist[PlayType.TRANSITION] = dist.get(PlayType.TRANSITION, 0) + 0.15

        # Normalizar
        total = sum(dist.values())
        dist = {k: v/total for k, v in dist.items()}

        # Sortear
        plays = list(dist.keys())
        weights = list(dist.values())
        return random.choices(plays, weights=weights)[0]


    def _create_shot_context(self, shooter: Jogador, defender: Optional[Jogador],
                             shot_type: ShotType, distance: float,
                             is_contested: bool, is_catch_and_shoot: bool,
                             is_off_dribble: bool, offense: Tecnico, defense: Tecnico) -> ShotContext:
        """Cria contexto do arremesso."""
        return ShotContext(
            shooter_id=shooter.nome,
            defender_id=defender.nome if defender else None,
            shot_type=shot_type,
            distance_feet=distance + random.uniform(-1.5, 1.5),
            is_contested=is_contested,
            is_catch_and_shoot=is_catch_and_shoot,
            is_off_dribble=is_off_dribble,
            time_remaining=self.state.shot_clock,
            quarter=self.state.quarter,
            score_diff=self.state.home_score - self.state.away_score,
            shooter_fatigue=shooter.fadiga,
            shooter_momentum=self.momentum.get_combined_modifier(
                shooter.nome, offense.nome, self.state.home_possession
            ),
            defender_height=defender.altura if defender else 195,
            defender_wingspan=defender.altura + 10 if defender else 205,
            home_court=self.state.home_possession and self.home_court
        )

    def _process_shot_result(self, play_type: PlayType, shooter: Jogador,
                             passer: Optional[Jogador], defender: Optional[Jogador],
                             outcome: ShotOutcome, offense: Tecnico, defense: Tecnico,
                             is_home: bool, time_elapsed: float, shot_type: ShotType) -> PossessionResult:
        """Processa resultado do arremesso."""
        points = outcome.points if outcome.made else 0
        assist_id = None

        # Atualizar stats do arremessador
        if outcome.made:
            if outcome.points == 3:
                shooter.registrar_arremesso_3(True)
            elif outcome.points == 2:
                shooter.registrar_arremesso_2(True)
            # Assistência
            ast_chance = self.ASSIST_CHANCE.get(play_type, 0.0)
            if outcome.points == 3:
                ast_chance = min(0.95, ast_chance + 0.2)
            if passer and passer is not shooter and ast_chance:
                if random.random() < ast_chance:
                    passer.registrar_assistencia()
                    assist_id = passer.nome

            self._add_score(points, is_home)
            self._record_score_event(shooter, points, is_home)

        else:
            if shot_type == ShotType.THREE_POINT:
                shooter.registrar_arremesso_3(False)
            else:
                shooter.registrar_arremesso_2(False)

            # Bloqueio
            if outcome.result == ShotResult.BLOCKED and defender:
                if shot_type in (ShotType.LAYUP, ShotType.DUNK):  # ajuda no garrafão: pivôs dão mais tocos
                    defs = [j for j in defense.titulares if j.pode_jogar] or [defender]
                    defender = random.choices(defs, weights=[max(1, j.get_habilidade_efetiva(Atributo.TOCO) - 35 + (j.altura - 195)) ** 1.5
                                                             + (40 if j is defender else 0) for j in defs])[0]
                defender.registrar_toco()
                self.momentum.record_defensive_play(defender.nome, defense.nome, "block", is_home, self.state.time_remaining)

        if random.random() < 0.5:
            shooter.adicionar_fadiga(1)

        # Descrição
        desc = self._generate_play_description(play_type, shooter, passer, defender, outcome, is_home)

        return PossessionResult(
            play_type=play_type,
            shooter_id=shooter.nome,
            shooter_name=shooter.nome,
            defender_id=defender.nome if defender else None,
            defender_name=defender.nome if defender else "N/A",
            shot_type=shot_type,
            shot_outcome=outcome,
            points_scored=points,
            assist_id=assist_id,
            time_elapsed=time_elapsed,
            description=desc,
            momentum_events=[]
        )




    def _get_player_attrs(self, jogador: Jogador) -> dict:
        """Extrai atributos relevantes do jogador."""
        if not jogador:
            return {}
        return {
            'height': jogador.altura,
            'weight': jogador.peso,
            'shooting_touch': (jogador.get_habilidade(Atributo.ARREMESSO_2) +
                              jogador.get_habilidade(Atributo.ARREMESSO_3)) // 2,
            'free_throw': jogador.get_habilidade(Atributo.ARREMESSO_2),  # proxy
            **{attr.value: jogador.get_habilidade(attr) for attr in Atributo}
        }


    def _find_player_by_id(self, coach: Tecnico, player_id: str) -> Optional[Jogador]:
        for j in coach.todos_jogadores:
            if j.nome == player_id:
                return j
        return None

    def _add_score(self, points: int, is_home: bool) -> None:
        if is_home:
            self.state.home_score += points
        else:
            self.state.away_score += points

    def _record_score_event(self, shooter: Jogador, points: int, is_home: bool) -> None:
        """Registra evento de pontuação no log."""
        evento = Evento(
            tipo=TipoEvento.PONTO_3 if points == 3 else TipoEvento.PONTO_2,
            quarto=self.state.quarter,
            tempo_restante=self._format_time(self.state.time_remaining),
            time_id="A" if is_home else "B",
            jogador_id=shooter.nome,
            jogador_nome=shooter.nome,
            pontos=points,
            descricao=f"{shooter.nome} marca {points} pontos"
        )
        self.event_log.registrar(evento)

    def _generate_play_description(self, play_type: PlayType, shooter: Jogador,
                                   passer: Optional[Jogador], defender: Optional[Jogador],
                                   outcome: ShotOutcome, is_home: bool) -> str:
        """Gera descrição textual da jogada."""
        team = "Casa" if is_home else "Fora"
        base = f"Q{self.state.quarter} {self._format_time(self.state.time_remaining)} {team} - "

        play_names = {
            PlayType.TRANSITION: "Contra-ataque",
            PlayType.HALF_COURT: "Ataque posicional",
            PlayType.PICK_AND_ROLL: "Pick and Roll",
            PlayType.ISO: "Isolamento",
            PlayType.POST_UP: "Post Up",
            PlayType.SPOT_UP: "Catch & Shoot",
            PlayType.CUT: "Corte",
            PlayType.OFF_SCREEN: "Saída de bloqueio",
            PlayType.HANDOFF: "Handoff",
            PlayType.PUTBACK: "Putback",
        }

        play_name = play_names.get(play_type, "Jogada")

        if outcome.made:
            shot_desc = {2: "cesta de 2", 3: "cesta de 3"}.get(outcome.points, "ponto")
            if passer and passer != shooter:
                return f"{base}{play_name}: {passer.nome} passa para {shooter.nome} -> {shot_desc}!"
            return f"{base}{play_name}: {shooter.nome} -> {shot_desc}!"
        else:
            miss_types = {
                ShotResult.MISSED_SHORT: "curto",
                ShotResult.MISSED_LONG: "longo",
                ShotResult.MISSED_LEFT: "esquerda",
                ShotResult.MISSED_RIGHT: "direita",
                ShotResult.BLOCKED: "bloqueado!" if defender else "errado",
            }
            miss_desc = miss_types.get(outcome.result, "errado")
            if defender and outcome.result == ShotResult.BLOCKED:
                return f"{base}{play_name}: {shooter.nome} tenta -> {defender.nome} TOCA! ({miss_desc})"
            return f"{base}{play_name}: {shooter.nome} -> {miss_desc}"

    def _format_time(self, seconds: float) -> str:
        mins = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{mins:02d}:{secs:02d}"

    def _get_score(self) -> dict:
        return {"home": self.state.home_score, "away": self.state.away_score}

    def _get_quarter_scores(self) -> list:
        return list(self._quarter_scores)

    def _get_final_stats(self) -> dict:
        return {
            "home": {
                "team": self.home.nome,
                "players": [self._player_stats(j) for j in self.home.todos_jogadores]
            },
            "away": {
                "team": self.away.nome,
                "players": [self._player_stats(j) for j in self.away.todos_jogadores]
            }
        }

    def _player_stats(self, j: Jogador) -> dict:
        s = j.stats
        return {
            "name": j.nome,
            "number": j.numero,
            "position": j.posicao.value,
            "pts": s.pontos,
            "reb": s.rebotes,
            "oreb": s.rebotes_ofensivos,
            "ast": s.assistencias,
            "stl": s.roubos,
            "blk": s.tocos,
            "to": s.turnovers,
            "pf": s.faltas_pessoais,
            "fg": f"{s.arremessos_convertidos}/{s.arremessos_tentados}",
            "3pt": f"{s.arremessos_3_convertidos}/{s.arremessos_3_tentados}",
            "ft": f"{s.lances_livres_convertidos}/{s.lances_livres_tentados}",
            "min": round(s.minutos_jogados, 1),
            "plus_minus": s.plus_minus,
        }

    def _get_play_by_play_summary(self) -> list:
        return [str(e) for e in self.event_log.eventos[-50:]]  # Últimos 50 eventos

    def _tipoff(self) -> None:
        """Simula salto inicial."""
        home_c = next((j for j in self.home.titulares if j.posicao == Posicao.PIVO), self.home.titulares[0])
        away_c = next((j for j in self.away.titulares if j.posicao == Posicao.PIVO), self.away.titulares[0])

        # Vantagem de altura
        home_adv = home_c.altura + home_c.get_habilidade_efetiva(Atributo.SALTO)
        away_adv = away_c.altura + away_c.get_habilidade_efetiva(Atributo.SALTO)

        home_wins = random.random() < (home_adv / (home_adv + away_adv))
        self.state.home_possession = home_wins

        self._emit("tipoff", {
            "winner": self.home.nome if home_wins else self.away.nome,
            "home_player": home_c.nome,
            "away_player": away_c.nome
        })

    INJURY_TYPES = [  # (descrição, quartos fora, peso)
        ("tornozelo torcido", 1, 40), ("cãibra", 1, 25), ("dor no joelho", 2, 15),
        ("lesão muscular", 3, 12), ("lesão grave", 99, 3),
    ]

    def _check_injuries(self, result: PossessionResult) -> Optional[Dict[str, Any]]:
        """Pequena chance de lesão por posse, maior com fadiga alta (~1 a cada 4-5 jogos por time)."""
        if not self.enable_injuries:
            return None
        for coach in (self.home, self.away):
            for j in list(coach.titulares):
                if not j.pode_jogar:
                    continue
                involved = j.nome in (result.shooter_id, result.defender_id, result.rebound_id)
                p = 0.00005 * self.injury_rate * (1 + j.fadiga / 40) * (2.5 if involved else 1)
                if random.random() < p:
                    label, quarters, _ = random.choices(self.INJURY_TYPES,
                                                        weights=[t[2] for t in self.INJURY_TYPES])[0]
                    j.lesionar(quarters)
                    sub = coach.auto_substituir(j)
                    if j in coach.titulares:  # sem reserva disponível: sai mesmo assim
                        coach.titulares.remove(j)
                        coach.reservas.append(j)
                    info = {"player": j.nome, "team": coach.nome, "home": coach is self.home,
                            "label": label, "quarters": quarters,
                            "replacement": sub.nome if sub else None}
                    self.injuries.append(info)
                    self._emit("injury", info)
                    return info
        return None

    # ==================== ROTAÇÃO (minutos-alvo como um técnico da NBA) ====================

    STARTER_MINUTES = [36, 34, 33, 32, 31]
    BENCH_MINUTES = [24, 20, 16, 10, 4]

    def _elapsed(self) -> float:
        q = self.state.quarter
        if q <= 4:
            return (q - 1) * self.quarter_seconds + (self.quarter_seconds - self.state.time_remaining)
        return 4 * self.quarter_seconds

    def _init_rotation(self, coach: Tecnico) -> None:
        key = lambda j: j.overall
        starters = sorted(coach.titulares, key=key, reverse=True)
        bench = sorted(coach.reservas, key=key, reverse=True)
        scale = self.quarter_seconds / 720
        for j, m in zip(starters, self.STARTER_MINUTES):
            self._targets[id(j)] = m * 60 * scale
        for i, j in enumerate(bench):
            self._targets[id(j)] = (self.BENCH_MINUTES[i] if i < len(self.BENCH_MINUTES) else 0) * 60 * scale
        self._starters[id(coach)] = list(coach.titulares)

    def _foul_trouble(self, j: Jogador) -> bool:
        q = self.state.quarter
        f = j.stats.faltas_pessoais
        if q >= 4:
            return f >= Jogador.LIMITE_FALTAS - 1 and self.state.time_remaining > 360
        return f >= q + 1

    def _swap(self, coach: Tecnico, out: Jogador, inn: Jogador) -> bool:
        try:
            if coach.substituir(out, inn):
                self._emit("substitution", {"home": coach is self.home, "out": out.nome, "in": inn.nome, "auto": True})
                return True
        except ValueError:
            pass
        return False

    def _bring_starters(self, coach: Tecnico) -> None:
        if id(coach) not in self._starters:
            self._init_rotation(coach)
        for st in self._starters[id(coach)]:
            if st in coach.titulares or not st.disponivel or st not in coach.reservas:
                continue
            # tira quem não é titular (prioriza mesma posição)
            outs = [j for j in coach.titulares if j not in self._starters[id(coach)]]
            if not outs:
                break
            out = next((j for j in outs if j.posicao == st.posicao), outs[0])
            self._swap(coach, out, st)

    def _rotation(self) -> None:
        for coach in (self.home, self.away):
            if id(coach) not in self._starters:
                self._init_rotation(coach)
            self._rotate(coach)

    def _rotate(self, coach: Tecnico) -> None:
        """Uma troca por bola morta: quem está mais 'devendo' minutos entra no lugar de quem passou da cota."""
        elapsed = self._elapsed()
        forced = [j for j in coach.titulares if not j.pode_jogar or j.fadiga > 90 or self._foul_trouble(j)]
        if not forced and self._manual_until.get(id(coach), -1) > elapsed:
            return
        bench = [j for j in coach.reservas if j.disponivel and not self._foul_trouble(j)]
        if not bench:
            return
        frac = min(1.0, elapsed / (4 * self.quarter_seconds))
        lead = (self.state.home_score - self.state.away_score) * (1 if coach is self.home else -1)
        target = lambda j: self._targets.get(id(j), 0.0)
        need = lambda j: target(j) * max(frac, 0.02) - self._secs.get(id(j), 0.0)
        q, trem = self.state.quarter, self.state.time_remaining
        if forced:
            out = forced[0]
            cands = sorted(bench, key=lambda j: (j.posicao != out.posicao, -target(j)))
            self._swap(coach, out, cands[0])
            return
        if q >= 4 and trem <= 360 and abs(lead) >= 20:  # garbage time: fundo do banco
            out = max(coach.titulares, key=target)
            inn = min(bench, key=target)
            if target(inn) < target(out):
                self._swap(coach, out, inn)
            return
        if q >= 4 and trem <= 300:  # reta final: melhores em quadra
            out = min(coach.titulares, key=target)
            inn = max(bench, key=target)
            if target(inn) > target(out) + 60:
                self._swap(coach, out, inn)
            return
        out = min(coach.titulares, key=need)
        best = max(bench, key=need)
        same_pos = [j for j in bench if j.posicao == out.posicao and need(j) >= need(best) - 60]
        inn = max(same_pos, key=need) if same_pos else best
        if need(inn) - need(out) > 100 and target(inn) > 0:
            self._swap(coach, out, inn)

    def _empty_possession(self, play_type: PlayType, time_elapsed: float) -> PossessionResult:
        return PossessionResult(
            play_type=play_type,
            shooter_id=None,
            shooter_name="N/A",
            defender_id=None,
            defender_name="N/A",
            shot_type=None,
            shot_outcome=None,
            points_scored=0,
            time_elapsed=time_elapsed,
            description="Posse vazia - sem jogadores aptos"
        )