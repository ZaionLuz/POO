"""API do fantasy (estilo Cartola) usada pelo app mobile."""
from __future__ import annotations

import hmac
import os
import threading
from typing import Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from src.fantasy import SCORING, FantasyError, FantasyService
from src.fantasy.rules import CAPTAIN_MULTIPLIER, START_BALANCE
from src.storage.database import get_db_session
from src.storage.models import FantasyLeague, FantasyLeagueMember, FantasyUser

router = APIRouter()
# Processar rodada mexe em muita coisa: uma de cada vez
ROUND_LOCK = threading.Lock()


def get_session():
    with get_db_session() as session:
        yield session


def get_service(session: Session = Depends(get_session)) -> FantasyService:
    return FantasyService(session)


def current_user(authorization: Optional[str] = Header(default=None),
                 svc: FantasyService = Depends(get_service)) -> FantasyUser:
    token = (authorization or "").removeprefix("Bearer ").strip()
    user = svc.user_by_token(token)
    if not user:
        raise HTTPException(401, "Faça login novamente.")
    return user


def _bad(e: FantasyError):
    raise HTTPException(400, str(e))


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=30)
    password: str = Field(min_length=6, max_length=128)
    team_name: str = Field(default="", max_length=40)


class LoginIn(BaseModel):
    username: str
    password: str


class LineupIn(BaseModel):
    slots: Dict[str, int]
    captain_id: int


class LeagueIn(BaseModel):
    name: str = Field(min_length=3, max_length=40)


class JoinIn(BaseModel):
    code: str = Field(min_length=4, max_length=8)


def _auth_payload(user: FantasyUser, token: str) -> dict:
    return {"token": token, "user": {"id": user.id, "username": user.username, "team_name": user.team_name,
                                      "balance": user.balance}}


@router.get("/rules")
def rules():
    return {"scoring": SCORING, "captain_multiplier": CAPTAIN_MULTIPLIER, "start_balance": START_BALANCE,
            "slots": {"starters": ["PG", "SG", "SF", "PF", "C"], "bench": ["B1", "B2", "B3"]}}


@router.post("/register", status_code=201)
def register(data: RegisterIn, svc: FantasyService = Depends(get_service)):
    try:
        user, token = svc.register(data.username, data.password, data.team_name)
    except FantasyError as e:
        _bad(e)
    return _auth_payload(user, token)


@router.post("/login")
def login(data: LoginIn, svc: FantasyService = Depends(get_service)):
    try:
        user, token = svc.login(data.username, data.password)
    except FantasyError as e:
        raise HTTPException(401, str(e))
    return _auth_payload(user, token)


@router.post("/logout")
def logout(user: FantasyUser = Depends(current_user), svc: FantasyService = Depends(get_service)):
    svc.logout(user)
    return {"ok": True}


@router.get("/me")
def me(user: FantasyUser = Depends(current_user), svc: FantasyService = Depends(get_service)):
    return svc.summary(user)


@router.get("/market")
def market(position: Optional[str] = None, team_id: Optional[int] = None, search: Optional[str] = None,
           sort: str = "price", svc: FantasyService = Depends(get_service)):
    rnd = svc.current_round()
    return {"round": rnd.number, "status": rnd.status, "players": svc.market(position, team_id, search, sort)}


@router.get("/players/{player_id}/history")
def player_history(player_id: int, svc: FantasyService = Depends(get_service)):
    return svc.player_history(player_id)


@router.get("/lineup")
def get_lineup(user: FantasyUser = Depends(current_user), svc: FantasyService = Depends(get_service)):
    return svc.lineup_dict(user)


@router.put("/lineup")
def put_lineup(data: LineupIn, user: FantasyUser = Depends(current_user),
               svc: FantasyService = Depends(get_service)):
    try:
        return svc.save_lineup(user, data.slots, data.captain_id)
    except FantasyError as e:
        _bad(e)


@router.get("/rounds/last")
def last_round(user: FantasyUser = Depends(current_user), svc: FantasyService = Depends(get_service)):
    rnd = svc.last_closed_round()
    if not rnd:
        return None
    return {**svc.lineup_dict(user, rnd), "ranking": svc.ranking(round_id=rnd.id, limit=20)}


@router.get("/ranking")
def ranking(round_id: Optional[int] = None, svc: FantasyService = Depends(get_service)):
    return svc.ranking(round_id=round_id)


@router.get("/leagues")
def my_leagues(user: FantasyUser = Depends(current_user), svc: FantasyService = Depends(get_service)):
    return svc.my_leagues(user)


@router.post("/leagues", status_code=201)
def create_league(data: LeagueIn, user: FantasyUser = Depends(current_user),
                  svc: FantasyService = Depends(get_service)):
    try:
        lg = svc.create_league(user, data.name)
    except FantasyError as e:
        _bad(e)
    return {"id": lg.id, "name": lg.name, "code": lg.code}


@router.post("/leagues/join")
def join_league(data: JoinIn, user: FantasyUser = Depends(current_user),
                svc: FantasyService = Depends(get_service)):
    try:
        lg = svc.join_league(user, data.code)
    except FantasyError as e:
        raise HTTPException(404, str(e))
    return {"id": lg.id, "name": lg.name, "code": lg.code}


@router.get("/leagues/{league_id}")
def league_detail(league_id: int, user: FantasyUser = Depends(current_user),
                  svc: FantasyService = Depends(get_service)):
    lg = svc.session.get(FantasyLeague, league_id)
    if not lg or not svc.session.get(FantasyLeagueMember, (league_id, user.id)):
        raise HTTPException(404, "Liga não encontrada.")
    last = svc.last_closed_round()
    return {"id": lg.id, "name": lg.name, "code": lg.code, "owner": lg.owner_id == user.id,
            "ranking": svc.ranking(league_id=lg.id),
            "round_ranking": svc.ranking(league_id=lg.id, round_id=last.id) if last else []}


@router.delete("/leagues/{league_id}/membership")
def leave_league(league_id: int, user: FantasyUser = Depends(current_user),
                 svc: FantasyService = Depends(get_service)):
    svc.leave_league(user, league_id)
    return {"ok": True}


@router.post("/admin/process-round")
def process_round(x_admin_key: Optional[str] = Header(default=None), svc: FantasyService = Depends(get_service)):
    """Fecha a rodada atual: simula os jogos, pontua e abre a próxima.

    Protegido por FANTASY_ADMIN_KEY. Em produção use FANTASY_ROUND_MINUTES para rodar sozinho.
    """
    key = os.environ.get("FANTASY_ADMIN_KEY")
    if not key or not x_admin_key or not hmac.compare_digest(key, x_admin_key):
        raise HTTPException(403, "Acesso restrito.")
    with ROUND_LOCK:
        return svc.process_round()


def process_round_job() -> dict:
    """Usado pelo agendador automático (main.py)."""
    with ROUND_LOCK, get_db_session() as session:
        return FantasyService(session).process_round()
