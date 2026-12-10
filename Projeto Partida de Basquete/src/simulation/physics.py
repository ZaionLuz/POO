"""Física realista de arremessos e rebotes para simulação de basquete."""

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple
import math
import random


class ShotType(Enum):
    """Tipos de arremesso."""
    LAYUP = "layup"           # 0-3 pés
    DUNK = "dunk"             # Enterrada
    MID_RANGE = "mid_range"   # 4-15 pés
    THREE_POINT = "three"     # 22-23.75 pés
    FREE_THROW = "free_throw" # Lance livre


class ShotResult(Enum):
    """Resultado do arremesso."""
    MADE = "made"
    MISSED_SHORT = "missed_short"
    MISSED_LONG = "missed_long"
    MISSED_LEFT = "missed_left"
    MISSED_RIGHT = "missed_right"
    BLOCKED = "blocked"
    FOUL = "foul"


@dataclass
class ShotContext:
    """Contexto do arremesso para cálculo de probabilidade."""
    shooter_id: str
    defender_id: Optional[str]
    shot_type: ShotType
    distance_feet: float
    is_contested: bool
    is_catch_and_shoot: bool
    is_off_dribble: bool
    time_remaining: float  # segundos no shot clock
    quarter: int
    score_diff: int  # positivo = time atacando lidera
    shooter_fatigue: int  # 0-100
    shooter_momentum: float  # -1 a 1
    defender_height: int  # cm
    defender_wingspan: int  # cm
    home_court: bool
    shooter_skill: float = 70.0   # nota do arremessador na zona (0-99)
    defender_skill: float = 65.0  # nota do defensor na zona (0-99)


@dataclass
class ShotOutcome:
    """Resultado detalhado do arremesso."""
    result: ShotResult
    made: bool
    points: int
    x_coord: float  # coordenada X na quadra (-25 a 25)
    y_coord: float  # coordenada Y na quadra (0 a 47)
    release_height: float  # altura do release em pés
    arc_height: float  # altura máxima do arco em pés
    entry_angle: float  # ângulo de entrada no aro
    spin_rate: float  # rotações por segundo
    description: str


class ShotPhysics:
    """
    Motor de física de arremessos baseado em dados reais da NBA.
    Usa curvas de probabilidade derivadas de tracking data (SportVU/Second Spectrum).
    """

    # Coeficientes base de conversão por zona (NBA league average 2023-24)
    BASE_FG_PCT = {
        ShotType.LAYUP: 0.645,
        ShotType.DUNK: 0.925,
        ShotType.MID_RANGE: 0.405,
        ShotType.THREE_POINT: 0.362,
        ShotType.FREE_THROW: 0.778,
    }

    # Distâncias médias por tipo (pés)
    AVG_DISTANCE = {
        ShotType.LAYUP: 2.5,
        ShotType.DUNK: 1.5,
        ShotType.MID_RANGE: 14.0,
        ShotType.THREE_POINT: 24.5,
        ShotType.FREE_THROW: 15.0,
    }

    # Variáveis de ajuste
    CONTESTED_PENALTY = 0.12  # -12% quando contestado
    FATIGUE_PENALTY_PER_10 = 0.015  # -1.5% por 10 de fadiga
    MOMENTUM_BOOST = 0.03  # +3% no momentum alto
    HEIGHT_ADVANTAGE_PER_INCH = 0.008  # +0.8% por polegada de vantagem
    HOME_COURT_BOOST = 0.012  # +1.2% em casa
    CLUTCH_PENALTY = 0.05  # -5% em situações clutch (últimos 5 min, diff <= 5)

    # Modelo calibrado para médias da NBA (2023-24). Pontos percentuais por ponto de nota.
    SKILL_REF = 70.0
    MODEL_BASE = {
        ShotType.LAYUP: 0.612, ShotType.DUNK: 0.89, ShotType.MID_RANGE: 0.42,
        ShotType.THREE_POINT: 0.39, ShotType.FREE_THROW: 0.78,
    }
    SKILL_COEF = {ShotType.LAYUP: 0.0032, ShotType.DUNK: 0.0010, ShotType.MID_RANGE: 0.0032,
                  ShotType.THREE_POINT: 0.0036, ShotType.FREE_THROW: 0.0045}
    DEFENSE_COEF = {ShotType.LAYUP: 0.0030, ShotType.DUNK: 0.0015, ShotType.MID_RANGE: 0.0020,
                    ShotType.THREE_POINT: 0.0018, ShotType.FREE_THROW: 0.0}
    CONTEST = {ShotType.LAYUP: 0.10, ShotType.DUNK: 0.06, ShotType.MID_RANGE: 0.06,
               ShotType.THREE_POINT: 0.07, ShotType.FREE_THROW: 0.0}
    DIST_SLOPE = {ShotType.LAYUP: 0.020, ShotType.DUNK: 0.0, ShotType.MID_RANGE: 0.007,
                  ShotType.THREE_POINT: 0.014, ShotType.FREE_THROW: 0.0}

    @classmethod
    def calculate_make_probability(cls, context: ShotContext) -> float:
        """Probabilidade de acerto: base da zona + habilidade - defesa - contestação - fadiga..."""
        t = context.shot_type
        p = cls.MODEL_BASE[t]
        p += cls.SKILL_COEF[t] * (context.shooter_skill - cls.SKILL_REF)
        if context.defender_id:
            p -= cls.DEFENSE_COEF[t] * (context.defender_skill - 65.0)
        if context.is_contested:
            p -= cls.CONTEST[t]
        p -= cls.DIST_SLOPE[t] * (context.distance_feet - cls.AVG_DISTANCE[t])
        if context.is_catch_and_shoot and not context.is_off_dribble:
            p += 0.015
        elif context.is_off_dribble and t != ShotType.FREE_THROW:
            p -= 0.015
        p -= context.shooter_fatigue / 100 * 0.06
        p += context.shooter_momentum * 0.02
        if context.home_court:
            p += 0.008
        if context.quarter >= 4 and context.time_remaining <= 300 and abs(context.score_diff) <= 5:
            p -= 0.015
        return max(0.05, min(0.97, p))

    @classmethod
    def simulate_shot(cls, context: ShotContext, shooter_attrs: dict,
                      defender_attrs: Optional[dict] = None) -> ShotOutcome:
        """Simula um arremesso completo com física."""
        prob = cls.calculate_make_probability(context)
        roll = random.random()
        made = roll < prob

        # Determinar coordenadas baseadas no tipo
        x, y = cls._get_shot_coordinates(context.shot_type, context.distance_feet)

        # Física do arco
        release_height = cls._calculate_release_height(shooter_attrs.get('height', 195))
        arc_height = cls._calculate_arc_height(context.shot_type, context.distance_feet)
        entry_angle = cls._calculate_entry_angle(context.shot_type, made)
        spin_rate = cls._calculate_spin_rate(shooter_attrs, context.shot_type)

        if made:
            result = ShotResult.MADE
            points = 3 if context.shot_type == ShotType.THREE_POINT else 2
            if context.shot_type == ShotType.FREE_THROW:
                points = 1
            desc = f"{context.shot_type.value.replace('_', ' ').title()} convertido!"
        else:
            # Tipo de erro baseado na distribuição real
            miss_type = cls._determine_miss_type(context, roll, prob)
            result = miss_type
            points = 0
            desc = f"{context.shot_type.value.replace('_', ' ').title()} errado ({miss_type.value.replace('_', ' ')})"

        return ShotOutcome(
            result=result,
            made=made,
            points=points,
            x_coord=x,
            y_coord=y,
            release_height=release_height,
            arc_height=arc_height,
            entry_angle=entry_angle,
            spin_rate=spin_rate,
            description=desc
        )

    @classmethod
    def _get_shot_coordinates(cls, shot_type: ShotType, distance: float) -> Tuple[float, float]:
        """Gera coordenadas realistas na meia-quadra de ataque (em pés).

        x: -25 a 25 (lateral, 0 = centro); y: 0 a 47 a partir da linha de fundo.
        O aro fica em (0, 5.25); a linha de 3 é 22 pés nos cantos e 23.75 no arco.
        """
        rim_y = 5.25
        if shot_type == ShotType.FREE_THROW:
            return (round(random.uniform(-0.5, 0.5), 1), 19.0)
        if shot_type == ShotType.THREE_POINT and random.random() < 0.3:
            x = random.choice([-1, 1]) * random.uniform(22.1, 23.5)
            return (round(x, 1), round(random.uniform(1.0, 13.5), 1))
        if shot_type == ShotType.LAYUP:
            dist, max_angle = random.uniform(1, 4), 80
        elif shot_type == ShotType.DUNK:
            dist, max_angle = random.uniform(0.5, 2), 60
        elif shot_type == ShotType.MID_RANGE:
            dist, max_angle = max(5.0, min(21.0, distance or 14)), 80
        else:
            dist, max_angle = max(23.9, min(28.0, distance or 24)), 68
        angle = math.radians(random.uniform(-max_angle, max_angle))
        x = dist * math.sin(angle)
        y = max(0.5, rim_y + dist * math.cos(angle))
        return (round(x, 1), round(y, 1))

    @classmethod
    def _calculate_release_height(cls, player_height_cm: int) -> float:
        """Altura do release baseada na altura do jogador."""
        # Release point ≈ altura * 0.85 + 1.5 pés (estendido)
        return round(player_height_cm * 0.0328 * 0.85 + 1.5, 1)

    @classmethod
    def _calculate_arc_height(cls, shot_type: ShotType, distance: float) -> float:
        """Altura máxima do arco (pés)."""
        base_arc = {
            ShotType.LAYUP: 10,
            ShotType.DUNK: 11,
            ShotType.MID_RANGE: 16,
            ShotType.THREE_POINT: 20,
            ShotType.FREE_THROW: 14,
        }
        # Arcos mais altos para arremessos mais longos
        return round(base_arc[shot_type] + distance * 0.15, 1)

    @classmethod
    def _calculate_entry_angle(cls, shot_type: ShotType, made: bool) -> float:
        """Ângulo de entrada no aro (graus). Ótimo: 45°."""
        if made:
            return round(random.uniform(42, 48), 1)
        else:
            # Errados tendem a ter ângulos mais extremos
            return round(random.uniform(30, 60), 1)

    @classmethod
    def _calculate_spin_rate(cls, attrs: dict, shot_type: ShotType) -> float:
        """Taxa de rotação (RPM). Backspin ideal: 130-160 RPM."""
        base = attrs.get('shooting_touch', 50)
        return round(100 + base * 0.8 + random.uniform(-15, 15), 1)

    @classmethod
    def _determine_miss_type(cls, context: ShotContext, roll: float, prob: float) -> ShotResult:
        """Determina tipo de erro baseado na física."""
        miss_margin = prob - roll  # quão longe errou

        block_p = {ShotType.LAYUP: 0.30, ShotType.DUNK: 0.24, ShotType.MID_RANGE: 0.10,
                   ShotType.THREE_POINT: 0.025}.get(context.shot_type, 0)
        block_p *= 1.3 if context.is_contested else 0.5
        block_p *= 1 + (context.defender_skill - 65) / 60
        if context.defender_id and random.random() < block_p:
            return ShotResult.BLOCKED
        if context.shot_type in (ShotType.LAYUP, ShotType.DUNK):
            return random.choice([ShotResult.MISSED_SHORT, ShotResult.MISSED_LONG])

        if miss_margin < -0.15:
            return ShotResult.MISSED_SHORT
        elif miss_margin < -0.05:
            return random.choice([ShotResult.MISSED_LEFT, ShotResult.MISSED_RIGHT])
        else:
            return ShotResult.MISSED_LONG


class ReboundPhysics:
    """Física de rebotes - posicionamento, timing, box out."""

    # Probabilidade base de rebote ofensivo por posição
    OFFENSIVE_REBOUND_RATE = {
        'PG': 0.035,
        'SG': 0.045,
        'SF': 0.075,
        'PF': 0.125,
        'C': 0.155,
    }

    @classmethod
    def _get_player_id(cls, player) -> str:
        """Get player ID from either Jogador or SQLAlchemy model."""
        if hasattr(player, 'id'):
            return str(player.id)
        elif hasattr(player, 'numero'):
            return str(player.numero)
        elif hasattr(player, 'jersey_number'):
            return str(player.jersey_number)
        return str(id(player))

    @classmethod
    def _get_player_position(cls, player) -> str:
        """Get player position as string from either Jogador or SQLAlchemy model."""
        if hasattr(player, 'posicao'):
            # Jogador enum
            pos = player.posicao
            if hasattr(pos, 'value'):
                pos = pos.value
            # Map Portuguese positions to standard codes
            pos_map = {'Armador': 'PG', 'Ala': 'SF', 'Pivô': 'C', 'Pivo': 'C'}
            return pos_map.get(pos, pos)
        elif hasattr(player, 'position'):
            # SQLAlchemy model
            pos = player.position
            if hasattr(pos, 'value'):
                return pos.value
            return pos
        return 'SF'

    @classmethod
    def _get_player_height(cls, player) -> int:
        """Get player height in cm."""
        if hasattr(player, 'altura'):
            return player.altura
        elif hasattr(player, 'height_cm'):
            return player.height_cm
        elif hasattr(player, 'height'):
            return player.height
        return 195

    @classmethod
    def _get_player_weight(cls, player) -> int:
        """Get player weight in kg."""
        if hasattr(player, 'peso'):
            return player.peso
        elif hasattr(player, 'weight_kg'):
            return player.weight_kg
        elif hasattr(player, 'weight'):
            return player.weight
        return 95

    @classmethod
    def _get_player_attribute(cls, player, attr_name: str) -> int:
        """Get player attribute value from either Jogador or SQLAlchemy model."""
        # Try Jogador's Habilidades
        if hasattr(player, '_habilidades'):
            from src.atributos import Atributo
            attr_map = {
                'vertical': Atributo.SALTO,
                'rebounding': Atributo.REBOTE_OFENSIVO,
                'strength': Atributo.FORCA,
                'hustle': Atributo.RESISTENCIA,
            }
            if attr_name in attr_map:
                return player._habilidades.get(attr_map[attr_name])
        # Try SQLAlchemy model attributes
        if hasattr(player, 'attributes') and isinstance(player.attributes, dict):
            return player.attributes.get(attr_name, 50)
        # Try direct attributes on SQLAlchemy model
        if hasattr(player, attr_name):
            return getattr(player, attr_name)
        # Map to SQLAlchemy column names
        column_map = {
            'vertical': 'vertical',
            'rebounding': 'offensive_rebound',
            'strength': 'strength',
            'hustle': 'stamina',
        }
        if attr_name in column_map and hasattr(player, column_map[attr_name]):
            return getattr(player, column_map[attr_name])
        return 50

    @classmethod
    def simulate_rebound(cls, shot_outcome: ShotOutcome,
                         offensive_players: list, defensive_players: list,
                         shooter_pos: str) -> Tuple[str, str, bool]:
        """
        Simula disputa de rebote.
        Retorna: (player_id, team_id, is_offensive)
        """
        # Posição do rebote baseada no erro
        rebound_x, rebound_y = cls._calculate_rebound_location(shot_outcome)

        # Calcular probabilidade para cada jogador
        all_players = []
        for p in offensive_players:
            prob = cls._calculate_rebound_prob(p, rebound_x, rebound_y, True, shooter_pos)
            all_players.append((p, 'offense', prob))
        for p in defensive_players:
            prob = cls._calculate_rebound_prob(p, rebound_x, rebound_y, False, shooter_pos)
            all_players.append((p, 'defense', prob))

        # Normalizar e sortear
        total = sum(p[2] for p in all_players)
        if total == 0:
            # Fallback
            winner = random.choice(all_players)
            return cls._get_player_id(winner[0]), winner[1], winner[1] == 'offense'

        weights = [p[2] / total for p in all_players]
        winner = random.choices(all_players, weights=weights)[0]

        return cls._get_player_id(winner[0]), winner[1], winner[1] == 'offense'

    @classmethod
    def _calculate_rebound_location(cls, shot: ShotOutcome) -> Tuple[float, float]:
        """Calcula onde a bola cai baseado no tipo de erro."""
        x, y = shot.x_coord, shot.y_coord

        if shot.result == ShotResult.MISSED_SHORT:
            # Cai antes do aro
            y = max(0, y - random.uniform(2, 6))
        elif shot.result == ShotResult.MISSED_LONG:
            # Cai além do aro
            y = min(47, y + random.uniform(3, 8))
        elif shot.result in (ShotResult.MISSED_LEFT, ShotResult.MISSED_RIGHT):
            # Cai para o lado
            x += random.uniform(-4, 4) * (1 if shot.result == ShotResult.MISSED_RIGHT else -1)
            y += random.uniform(-2, 2)

        return (round(x, 1), round(max(0, min(47, y)), 1))

    @classmethod
    def _calculate_rebound_prob(cls, player, x: float, y: float,
                                 is_offensive: bool, shooter_pos: str) -> float:
        """Probabilidade de um jogador pegar o rebote."""
        # Atributos base - usando helpers para compatibilidade com ambos os tipos
        height = cls._get_player_height(player)
        weight = cls._get_player_weight(player)
        vertical = cls._get_player_attribute(player, 'vertical')
        rebounding = cls._get_player_attribute(player, 'rebounding')
        strength = cls._get_player_attribute(player, 'strength')
        hustle = cls._get_player_attribute(player, 'hustle')

        # Distância do jogador ao rebote (aproximado pela posição)
        pos = cls._get_player_position(player)
        pos_factor = cls._get_position_rebound_factor(pos, is_offensive, shooter_pos)

        # Box out advantage para defesa
        box_out = 1.0
        if not is_offensive:
            box_out = 1.3  # Defesa tem vantagem de box out

        # Cálculo ponderado
        prob = (
            (height / 220) * 0.20 +
            (weight / 130) * 0.10 +
            (vertical / 100) * 0.25 +
            (rebounding / 100) * 0.30 +
            (strength / 100) * 0.10 +
            (hustle / 100) * 0.05
        ) * pos_factor * box_out

        return max(0.01, prob)

    @classmethod
    def _get_position_rebound_factor(cls, position: str, is_offensive: bool,
                                      shooter_pos: str) -> float:
        """Fator de posição para rebotes."""
        base_rates = cls.OFFENSIVE_REBOUND_RATE if is_offensive else {
            'PG': 0.08, 'SG': 0.10, 'SF': 0.15, 'PF': 0.25, 'C': 0.35
        }
        return base_rates.get(position, 0.10) * 10  # Normalizar