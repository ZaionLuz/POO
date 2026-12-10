"""Partidas: simulação ao vivo (passo a passo) e persistência no banco."""
from __future__ import annotations

import random
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from src.simulation.play_by_play import PlayByPlayEngine
from src.storage.models import Game, GameLog, GameModeEnum, Player
from src.storage.repository import TeamSeasonStatsRepository

from .team_builder import BuiltTeam, build_team


@dataclass
class GameSettings:
    quarter_length: int = 12
    home_court_advantage: bool = True
    enable_fatigue: bool = True
    enable_momentum: bool = True
    enable_injuries: bool = True


@dataclass
class LiveGame:
    """Partida em andamento: encapsula o motor e os times do banco."""
    home: BuiltTeam
    away: BuiltTeam
    settings: GameSettings = field(default_factory=GameSettings)
    engine: PlayByPlayEngine = field(init=False)

    def __post_init__(self) -> None:
        self.engine = PlayByPlayEngine(
            self.home.coach, self.away.coach,
            home_court=self.settings.home_court_advantage,
            quarter_length=self.settings.quarter_length,
            enable_injuries=self.settings.enable_injuries,
        )

    # ---- delegação ----
    def start(self) -> None:
        self.engine.start()

    def step(self) -> Optional[Dict[str, Any]]:
        play = self.engine.step()
        self._apply_rules()
        return play

    def _apply_rules(self) -> None:
        """Aplica opções desligadas nas configurações (sem fadiga / sem momentum)."""
        if not self.settings.enable_fatigue:
            for j in self.home.players + self.away.players:
                j.recuperar_fadiga(100)
        if not self.settings.enable_momentum:
            mom = self.engine.momentum
            for tm in (mom.home_momentum, mom.away_momentum):
                tm.value, tm.current_run, tm.home_crowd = 0.0, 0, 0.0
            for pm in mom.player_momentum.values():
                pm.value = 0.0
                pm.hot_streak = pm.cold_streak = 0

    @property
    def finished(self) -> bool:
        return self.engine.is_finished

    @property
    def result(self) -> Optional[dict]:
        return self.engine.result

    def snapshot(self) -> Dict[str, Any]:
        st = self.engine.state
        mom = self.engine.momentum
        return {
            "quarter": st.quarter,
            "clock": self.engine._format_time(st.time_remaining),
            "time_remaining": st.time_remaining,
            "home_score": st.home_score,
            "away_score": st.away_score,
            "home_possession": st.home_possession,
            "home_timeouts": st.home_timeouts,
            "away_timeouts": st.away_timeouts,
            "momentum": max(-1.0, min(1.0, (mom.home_momentum.value - mom.away_momentum.value) / 2)),
            "home_on_court": [j.nome for j in self.home.coach.titulares],
            "away_on_court": [j.nome for j in self.away.coach.titulares],
            "finished": self.engine.is_finished,
        }

    def simulate_rest(self) -> dict:
        while not self.finished:
            self.step()
        return self.result


class GameService:
    """Cria partidas a partir do banco e salva resultados."""

    def __init__(self, session: Session):
        self.session = session

    def new_game(self, home_team_id: int, away_team_id: int,
                 settings: Optional[GameSettings] = None) -> LiveGame:
        if home_team_id == away_team_id:
            raise ValueError("Escolha dois times diferentes.")
        return LiveGame(build_team(self.session, home_team_id),
                        build_team(self.session, away_team_id),
                        settings or GameSettings())

    def quick_sim(self, home_team_id: int, away_team_id: int,
                  settings: Optional[GameSettings] = None, **save_kwargs) -> Game:
        live = self.new_game(home_team_id, away_team_id, settings)
        live.simulate_rest()
        return self.save(live, **save_kwargs)

    def save(self, live: LiveGame, season_id: Optional[int] = None, week: Optional[int] = None,
             mode: GameModeEnum = GameModeEnum.EXHIBITION, is_playoffs: bool = False,
             playoff_round: Optional[str] = None) -> Game:
        """Persiste partida finalizada (placar, quartos, box score, play-by-play e game logs)."""
        if not live.finished:
            raise ValueError("A partida ainda não terminou.")
        res = live.result
        quarters = res.get("quarters", [])

        def q(side: str, n: int) -> int:
            return sum(x[side] for x in quarters if x["quarter"] == n)

        def ot(side: str) -> int:
            return sum(x[side] for x in quarters if x["quarter"] > 4)

        home_box = res["stats"]["home"]["players"]
        away_box = res["stats"]["away"]["players"]
        for built, box in ((live.home, home_box), (live.away, away_box)):
            for p in box:
                p["position"] = built.positions.get(p["name"], p["position"])

        def team_totals(box: List[dict]) -> Dict[str, Any]:
            fgm = sum(int(p["fg"].split("/")[0]) for p in box)
            fga = sum(int(p["fg"].split("/")[1]) for p in box)
            tpm = sum(int(p["3pt"].split("/")[0]) for p in box)
            tpa = sum(int(p["3pt"].split("/")[1]) for p in box)
            ftm = sum(int(p["ft"].split("/")[0]) for p in box)
            fta = sum(int(p["ft"].split("/")[1]) for p in box)
            return {
                "fg_pct": round(fgm / fga * 100, 1) if fga else 0.0,
                "fg3_pct": round(tpm / tpa * 100, 1) if tpa else 0.0,
                "ft_pct": round(ftm / fta * 100, 1) if fta else 0.0,
                "reb": sum(p["reb"] for p in box), "ast": sum(p["ast"] for p in box),
                "to": sum(p["to"] for p in box), "pf": sum(p["pf"] for p in box),
            }

        ht, at = team_totals(home_box), team_totals(away_box)
        mvp_id = live.home.player_ids.get(res["mvp"]) or live.away.player_ids.get(res["mvp"])

        game = Game(
            game_id=f"G{datetime.now():%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6]}",
            home_team_id=live.home.team_id, away_team_id=live.away.team_id,
            home_score=res["home_score"], away_score=res["away_score"],
            home_q1=q("home", 1), home_q2=q("home", 2), home_q3=q("home", 3), home_q4=q("home", 4),
            away_q1=q("away", 1), away_q2=q("away", 2), away_q3=q("away", 3), away_q4=q("away", 4),
            home_ot=ot("home"), away_ot=ot("away"),
            mode=mode, season_id=season_id, week=week, is_playoffs=is_playoffs,
            playoff_round=playoff_round, quarter_length=live.settings.quarter_length,
            home_fg_pct=ht["fg_pct"], away_fg_pct=at["fg_pct"],
            home_3p_pct=ht["fg3_pct"], away_3p_pct=at["fg3_pct"],
            home_ft_pct=ht["ft_pct"], away_ft_pct=at["ft_pct"],
            home_rebounds=ht["reb"], away_rebounds=at["reb"],
            home_assists=ht["ast"], away_assists=at["ast"],
            home_turnovers=ht["to"], away_turnovers=at["to"],
            home_fouls=ht["pf"], away_fouls=at["pf"],
            mvp_player_id=mvp_id,
            play_by_play=res.get("plays", []),
            momentum_data={"summary": res.get("momentum_summary", {}),
                           "series": [p["momentum"] for p in res.get("plays", [])]},
            box_score={"home": res["stats"]["home"], "away": res["stats"]["away"],
                       "quarters": quarters, "mvp": res["mvp"]},
        )
        self.session.add(game)
        self.session.flush()

        for built, box in ((live.home, home_box), (live.away, away_box)):
            starters = {j.nome for j in built.coach.titulares}
            for p in box:
                pid = built.player_ids.get(p["name"])
                if pid is None:
                    continue
                fgm, fga = map(int, p["fg"].split("/"))
                tpm, tpa = map(int, p["3pt"].split("/"))
                ftm, fta = map(int, p["ft"].split("/"))
                self.session.add(GameLog(
                    game_id=game.id, player_id=pid, team_id=built.team_id,
                    minutes=p["min"], fgm=fgm, fga=fga, fg3m=tpm, fg3a=tpa, ftm=ftm, fta=fta,
                    points=p["pts"], offensive_rebounds=p.get("oreb", 0), defensive_rebounds=p["reb"] - p.get("oreb", 0), assists=p["ast"],
                    steals=p["stl"], blocks=p["blk"], turnovers=p["to"], personal_fouls=p["pf"],
                    plus_minus=p["plus_minus"], started=p["name"] in starters,
                ))

        if season_id is not None:
            self._update_injuries(live, res.get("injuries", []))
        if season_id is not None and not is_playoffs:
            TeamSeasonStatsRepository(self.session).update_from_game(season_id, game)
        self.session.commit()
        return game

    # Jogos de ausência por gravidade (quartos fora na partida -> jogos fora na temporada)
    GAMES_OUT = {1: (0, 0), 2: (1, 2), 3: (2, 5), 99: (6, 15)}

    def _update_injuries(self, live: LiveGame, injuries: List[dict]) -> None:
        """Lesões da partida passam a valer na temporada; quem já estava fora cumpre um jogo."""
        team_ids = (live.home.team_id, live.away.team_id)
        for p in self.session.query(Player).filter(Player.team_id.in_(team_ids), Player.is_injured.is_(True)):
            p.injury_weeks_remaining = max(0, (p.injury_weeks_remaining or 0) - 1)
            if p.injury_weeks_remaining == 0:
                p.is_injured, p.injury_type = False, None
        for inj in injuries:
            built = live.home if inj["home"] else live.away
            pid = built.player_ids.get(inj["player"])
            lo, hi = self.GAMES_OUT.get(inj["quarters"], (0, 0))
            games = random.randint(lo, hi)
            if pid is None or games == 0:
                continue
            p = self.session.get(Player, pid)
            p.is_injured, p.injury_type, p.injury_weeks_remaining = True, inj["label"], games
