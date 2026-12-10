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
    POSSESSION_TIME = {
        PlayType.TRANSITION: (3, 7),
        PlayType.HALF_COURT: (12, 18),
        PlayType.PICK_AND_ROLL: (10, 16),
        PlayType.ISO: (8, 14),
        PlayType.POST_UP: (8, 14),
        PlayType.SPOT_UP: (5, 10),
        PlayType.CUT: (4, 8),
        PlayType.OFF_SCREEN: (6, 11),
        PlayType.HANDOFF: (7, 12),
        PlayType.PUTBACK: (1, 3),
        PlayType.FREE_THROW: (0, 0),  # tempo não conta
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
        PlayType.PICK_AND_ROLL: 0.65, PlayType.HALF_COURT: 0.6, PlayType.SPOT_UP: 0.9,
        PlayType.CUT: 0.9, PlayType.HANDOFF: 0.75, PlayType.TRANSITION: 0.5,
        PlayType.POST_UP: 0.35, PlayType.ISO: 0.05, PlayType.OFF_SCREEN: 0.9,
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

        self._check_auto_substitutions()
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
        if result.rebound_type != "offensive":
            self.state.home_possession = not self.state.home_possession

        # Minutos, +/- e descanso do banco
        diff = result.points_scored if offense_home else -result.points_scored
        for coach, sign in ((self.home, 1), (self.away, -1)):
            on_court = set(id(j) for j in coach.titulares)
            for j in coach.todos_jogadores:
                if id(j) in on_court:
                    j.adicionar_minutos(result.time_elapsed / 60)
                    if diff:
                        j.ajustar_plus_minus(diff * sign)
                else:
                    j.recuperar_fadiga(2)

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
            self._emit("substitution", {"home": home, "out": player_out, "in": player_in})
        return bool(ok)

    def _simulate_possession(self, play_type: PlayType) -> PossessionResult:
        """Simula uma posse de bola completa."""
        offense = self.home if self.state.home_possession else self.away
        defense = self.away if self.state.home_possession else self.home
        is_home = self.state.home_possession

        # Tempo da posse
        min_t, max_t = self.POSSESSION_TIME.get(play_type, (10, 16))
        time_elapsed = random.uniform(min_t, max_t)
        time_elapsed = min(time_elapsed, self.state.time_remaining, self.state.shot_clock)

        # Escolher jogadores
        shooter = offense.escolher_arremessador()
        passer = offense.escolher_passador(excluir=shooter)
        defender = defense.escolher_defensor(shooter) if shooter else None

        if not shooter:
            return self._empty_possession(play_type, time_elapsed)

        # Turnover (com chance de roubo do defensor)
        handler = passer if (passer and random.random() < 0.45) else shooter
        if play_type != PlayType.PUTBACK:
            tov = self._try_turnover(handler, defense, is_home, play_type, time_elapsed)
            if tov is not None:
                return tov

        # Adicionar fadiga
        shooter.adicionar_fadiga(random.randint(1, 3))
        if defender:
            defender.adicionar_fadiga(random.randint(1, 2))

        # Determinar tipo de arremesso baseado na jogada
        shot_type, shot_context = self._determine_shot(play_type, shooter, defender, offense, defense)

        if shot_type == ShotType.FREE_THROW:
            return self._simulate_free_throws(shooter, offense, defense, time_elapsed)

        # Falta no arremesso: 2 ou 3 lances livres
        foul_chance = 0.16 if shot_type in (ShotType.LAYUP, ShotType.DUNK) else 0.06
        if defender and random.random() < foul_chance:
            return self._shooting_foul(shooter, defender, offense, defense, shot_type, play_type, time_elapsed, is_home)

        # Simular arremesso
        shooter_attrs = self._get_player_attrs(shooter)
        defender_attrs = self._get_player_attrs(defender) if defender else None
        outcome = ShotPhysics.simulate_shot(shot_context, shooter_attrs, defender_attrs)

        # Processar resultado
        result = self._process_shot_result(
            play_type, shooter, passer, defender, outcome,
            offense, defense, is_home, time_elapsed, shot_type
        )

        # Rebote se errou
        if not outcome.made and outcome.result != ShotResult.BLOCKED:
            rebound_result = self._simulate_rebound(outcome, offense, defense, is_home)
            result.rebound_id = rebound_result[0]
            result.rebound_type = "offensive" if rebound_result[2] else "defensive"

            if result.rebound_type == "offensive":
                # Putback attempt
                putback_shooter = self._find_player_by_id(offense, rebound_result[0])
                if putback_shooter:
                    putback_result = self._simulate_putback(putback_shooter, defense, is_home)
                    if putback_result.made:
                        putback_shooter.registrar_arremesso_2(True)
                    else:
                        putback_shooter.registrar_arremesso_2(False)
                    if putback_result.made:
                        result.points_scored += putback_result.points
                        result.shot_outcome = putback_result
                        self._add_score(putback_result.points, is_home)
                        self._record_score_event(putback_shooter, putback_result.points, is_home)

        # Atualizar momentum
        if outcome.made:
            self.momentum.record_shot(
                shooter.nome, offense.nome, True, outcome.points,
                shot_type.value, self.state.time_remaining, is_home
            )
        else:
            self.momentum.record_shot(
                shooter.nome, offense.nome, False, 0,
                shot_type.value, self.state.time_remaining, is_home
            )

        return result

    def _shooting_foul(self, shooter: Jogador, defender: Jogador, offense: Tecnico, defense: Tecnico,
                       shot_type: ShotType, play_type: PlayType, time_elapsed: float,
                       is_home: bool) -> PossessionResult:
        defender.adicionar_falta()
        if is_home:
            self.state.away_fouls += 1
        else:
            self.state.home_fouls += 1
        n = 3 if shot_type == ShotType.THREE_POINT else 2
        made = 0
        last = None
        for _ in range(n):
            last = self._simulate_free_throws(shooter, offense, defense, 0)
            made += last.points_scored
        team = "Casa" if is_home else "Fora"
        desc = (f"Q{self.state.quarter} {self._format_time(self.state.time_remaining)} {team} - "
                f"Falta de {defender.nome}: {shooter.nome} converte {made}/{n} lances livres")
        last.play_type = play_type
        last.defender_id, last.defender_name = defender.nome, defender.nome
        last.points_scored = made
        last.foul_type = "shooting"
        last.time_elapsed = time_elapsed
        last.description = desc
        last.shot_outcome.made = made > 0
        last.shot_outcome.points = made
        return last

    def _try_turnover(self, handler: Jogador, defense: Tecnico, is_home: bool,
                      play_type: PlayType, time_elapsed: float) -> Optional[PossessionResult]:
        """~13% das posses terminam em erro; parte delas é roubo de bola."""
        defender = defense.escolher_defensor(handler)
        manejo = handler.get_habilidade_efetiva(Atributo.MANEJO)
        roubo = defender.get_habilidade_efetiva(Atributo.ROUBO) if defender else 50
        chance = max(0.06, min(0.22, 0.13 + (roubo - manejo) / 400))
        if random.random() >= chance:
            return None
        handler.registrar_turnover()
        steal = defender is not None and random.random() < 0.55
        offense = self.home if is_home else self.away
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
            time_elapsed=min(time_elapsed, random.uniform(3, 12)), description=desc,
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

    def _determine_shot(self, play_type: PlayType, shooter: Jogador,
                        defender: Optional[Jogador], offense: Tecnico,
                        defense: Tecnico) -> tuple:
        """Determina tipo e contexto do arremesso."""
        # Atributos do arremessador
        attrs = self._get_player_attrs(shooter)

        # Posição base
        pos = shooter.posicao

        # Lógica por tipo de jogada
        if play_type == PlayType.TRANSITION:
            # Transição: layup/dunk ou 3 em transição
            if attrs.get(Atributo.VELOCIDADE, 50) > 70 and random.random() < 0.3:
                return ShotType.THREE_POINT, self._create_shot_context(
                    shooter, defender, ShotType.THREE_POINT, 24,
                    is_contested=False, is_catch_and_shoot=True, is_off_dribble=False,
                    offense=offense, defense=defense
                )
            return ShotType.LAYUP, self._create_shot_context(
                shooter, defender, ShotType.LAYUP, 3,
                is_contested=random.random() < 0.4, is_catch_and_shoot=True, is_off_dribble=False,
                offense=offense, defense=defense
            )

        elif play_type == PlayType.PICK_AND_ROLL:
            # PnR: mid-range ou 3 do ball handler, ou roll para layup
            roll_man = self._find_roll_man(offense)
            if roll_man and random.random() < 0.35:
                return ShotType.LAYUP, self._create_shot_context(
                    roll_man, defender, ShotType.LAYUP, 4,
                    is_contested=random.random() < 0.3, is_catch_and_shoot=True, is_off_dribble=False,
                    offense=offense, defense=defense
                )
            return ShotType.MID_RANGE, self._create_shot_context(
                shooter, defender, ShotType.MID_RANGE, 15,
                is_contested=random.random() < 0.6, is_catch_and_shoot=False, is_off_dribble=True,
                offense=offense, defense=defense
            )

        elif play_type == PlayType.ISO:
            # ISO: arremesso do criador
            if attrs.get(Atributo.ARREMESSO_3, 50) > 75 and random.random() < 0.4:
                return ShotType.THREE_POINT, self._create_shot_context(
                    shooter, defender, ShotType.THREE_POINT, 25,
                    is_contested=True, is_catch_and_shoot=False, is_off_dribble=True,
                    offense=offense, defense=defense
                )
            return ShotType.MID_RANGE, self._create_shot_context(
                shooter, defender, ShotType.MID_RANGE, 16,
                is_contested=True, is_catch_and_shoot=False, is_off_dribble=True,
                offense=offense, defense=defense
            )

        elif play_type == PlayType.POST_UP:
            # Post up: layup/hook shot
            return ShotType.LAYUP, self._create_shot_context(
                shooter, defender, ShotType.LAYUP, 5,
                is_contested=True, is_catch_and_shoot=False, is_off_dribble=True,
                offense=offense, defense=defense
            )

        elif play_type == PlayType.SPOT_UP:
            # Catch & shoot 3
            return ShotType.THREE_POINT, self._create_shot_context(
                shooter, defender, ShotType.THREE_POINT, 24,
                is_contested=random.random() < 0.5, is_catch_and_shoot=True, is_off_dribble=False,
                offense=offense, defense=defense
            )

        elif play_type == PlayType.CUT:
            # Cut: layup/dunk
            return ShotType.LAYUP, self._create_shot_context(
                shooter, defender, ShotType.LAYUP, 3,
                is_contested=random.random() < 0.3, is_catch_and_shoot=True, is_off_dribble=False,
                offense=offense, defense=defense
            )

        elif play_type == PlayType.PUTBACK:
            return ShotType.LAYUP, self._create_shot_context(
                shooter, defender, ShotType.LAYUP, 2,
                is_contested=random.random() < 0.2, is_catch_and_shoot=True, is_off_dribble=False,
                offense=offense, defense=defense
            )

        # Default: half court offense
        shot_choice = random.choices(
            [ShotType.THREE_POINT, ShotType.MID_RANGE, ShotType.LAYUP],
            weights=[
                offense.tatica.arremessos_3 / 100 * 0.6,
                (100 - offense.tatica.arremessos_3) / 100 * 0.6 * 0.7,
                offense.tatica.ataque_interior / 100 * 0.4
            ]
        )[0]

        dist_map = {ShotType.THREE_POINT: 24, ShotType.MID_RANGE: 16, ShotType.LAYUP: 6}
        context = self._create_shot_context(
            shooter, defender, shot_choice, dist_map[shot_choice],
            is_contested=random.random() < 0.65,
            is_catch_and_shoot=shot_choice == ShotType.THREE_POINT and random.random() < 0.5,
            is_off_dribble=shot_choice != ShotType.THREE_POINT,
            offense=offense, defense=defense
        )
        return shot_choice, context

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
            if outcome.result != ShotResult.BLOCKED:
                if shot_type == ShotType.THREE_POINT:
                    shooter.registrar_arremesso_3(False)
                else:
                    shooter.registrar_arremesso_2(False)

            # Bloqueio
            if outcome.result == ShotResult.BLOCKED and defender:
                defender.registrar_toco()
                self.momentum.record_defensive_play(defender.nome, defense.nome, "block", is_home, self.state.time_remaining)

        # Fadiga extra por esforço
        shooter.adicionar_fadiga(2)
        if defender:
            defender.adicionar_fadiga(1)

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

    def _simulate_rebound(self, shot: ShotOutcome, offense: Tecnico, defense: Tecnico,
                          is_home: bool) -> tuple:
        """Simula disputa de rebote."""
        off_players = [j for j in offense.titulares if j.pode_jogar]
        def_players = [j for j in defense.titulares if j.pode_jogar]

        # Fallback se ninguém puder jogar
        if not off_players:
            off_players = [j for j in offense.titulares]
        if not def_players:
            def_players = [j for j in defense.titulares]
        if not off_players and not def_players:
            # Last resort - return dummy
            return ("unknown", "defense", False)

        pid, side, offensive = ReboundPhysics.simulate_rebound(shot, off_players, def_players, shooter_pos="")
        pool = off_players if offensive else def_players
        # quem pega o rebote: ponderado por altura e habilidade de rebote (distribuição realista)
        attr = Atributo.REBOTE_OFENSIVO if offensive else Atributo.REBOTE_DEFENSIVO
        weights = [max(1.0, (j.get_habilidade_efetiva(attr) - 30) * 1.0 + (j.altura - 180) * 0.8) ** 1.3 for j in pool]
        player = random.choices(pool, weights=weights)[0]
        if offensive:
            player.registrar_rebote_ofensivo()
        else:
            player.registrar_rebote_defensivo()
        return (player.nome, side, offensive)

    def _simulate_putback(self, shooter: Jogador, defense: Tecnico, is_home: bool) -> ShotOutcome:
        """Simula tentativa de putback."""
        defender = defense.escolher_defensor(shooter)
        context = self._create_shot_context(
            shooter, defender, ShotType.LAYUP, 2,
            is_contested=True, is_catch_and_shoot=True, is_off_dribble=False,
            offense=self.home if is_home else self.away, defense=defense
        )
        return ShotPhysics.simulate_shot(context, self._get_player_attrs(shooter),
                                         self._get_player_attrs(defender) if defender else None)

    def _simulate_free_throws(self, shooter: Jogador, offense: Tecnico,
                              defense: Tecnico, time_elapsed: float) -> PossessionResult:
        """Simula lances livres."""
        ft_attrs = self._get_player_attrs(shooter)
        ft_pct = ft_attrs.get('free_throw', 75) / 100

        # Ajustes
        ft_pct *= (1 - shooter.fadiga / 100 * 0.1)
        ft_pct += self.momentum.get_combined_modifier(shooter.nome, offense.nome, self.state.home_possession)
        ft_pct = max(0.35, min(0.95, ft_pct))

        made = random.random() < ft_pct
        points = 1 if made else 0

        if made:
            shooter.registrar_lance_livre(True)
            self._add_score(1, self.state.home_possession)
            self._record_score_event(shooter, 1, self.state.home_possession)
        else:
            shooter.registrar_lance_livre(False)

        outcome = ShotOutcome(
            result=ShotResult.MADE if made else ShotResult.MISSED_SHORT,
            made=made,
            points=points,
            x_coord=0, y_coord=15,
            release_height=7, arc_height=14, entry_angle=45, spin_rate=140,
            description="Lance livre " + ("convertido" if made else "errado")
        )

        return PossessionResult(
            play_type=PlayType.FREE_THROW,
            shooter_id=shooter.nome,
            shooter_name=shooter.nome,
            defender_id=None,
            defender_name="N/A",
            shot_type=ShotType.FREE_THROW,
            shot_outcome=outcome,
            points_scored=points,
            time_elapsed=0,
            description=f"Lance livre de {shooter.nome} - {'convertido' if made else 'errado'}"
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

    def _find_roll_man(self, offense: Tecnico) -> Optional[Jogador]:
        """Encontra o 'roll man' no pick and roll (geralmente pivô)."""
        bigs = [j for j in offense.titulares if j.posicao == Posicao.PIVO and j.pode_jogar]
        if bigs:
            return max(bigs, key=lambda j: j.get_habilidade_efetiva(Atributo.LAYUP))
        return None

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

    def _check_auto_substitutions(self) -> None:
        """Verifica e executa substituições automáticas."""
        for coach in [self.home, self.away]:
            for cansado in coach.verificar_substituicoes_necessarias():
                coach.auto_substituir(cansado)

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