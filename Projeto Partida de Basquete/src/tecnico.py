"""Classe Técnico - Gerenciador de time e táticas."""

from dataclasses import dataclass, field
from typing import List, Optional, Dict
from enum import Enum
import random

from .jogador import Jogador, Posicao, StatusJogador, Armador, Ala, Pivo
from .atributos import Atributo
from .eventos import GerenciadorEventos, TipoEvento, Evento


class EsquemaOfensivo(Enum):
    """Esquemas ofensivos disponíveis."""
    PICK_AND_ROLL = "pick_and_roll"
    ISO = "iso"
    MOTION = "motion_offense"
    POST_UP = "post_up"
    TRANSICAO = "transicao"
    TRIANGLE = "triangle"


class EsquemaDefensivo(Enum):
    """Esquemas defensivos disponíveis."""
    INDIVIDUAL = "individual"
    ZONA_2_3 = "zona_2_3"
    ZONA_3_2 = "zona_3_2"
    PRESSAO_TOTAL = "pressao_total"
    HEDGE = "hedge"
    DROP = "drop"


@dataclass
class TaticaTime:
    """Configuração tática do time."""
    esquema_ofensivo: EsquemaOfensivo = EsquemaOfensivo.MOTION
    esquema_defensivo: EsquemaDefensivo = EsquemaDefensivo.INDIVIDUAL
    ritmo: int = 50  # 0-100 (lento -> rápido)
    arremessos_3: int = 50  # 0-100 (poucos -> muitos)
    ataque_interior: int = 50  # 0-100 (perímetro -> garrafão)
    pressao_defensiva: int = 50  # 0-100 (suave -> intensa)
    rebote_ofensivo: int = 50  # 0-100 (segurança -> crash the boards)

    # Matchups específicos
    matchups: Dict[str, str] = field(default_factory=dict)  # jogador_id -> jogador_id adversário

    # Rotações
    minutos_titulares: int = 32
    minutos_reservas: int = 16


class Tecnico:
    """Técnico gerencia o time, rotações, táticas e substituições."""

    MAX_JOGADORES = 15  # Elenco completo (NBA: 15 roster, 13 active)
    MAX_QUADRA = 5

    def __init__(self, nome: str, registro: str = ""):
        self._nome = nome
        self._registro = registro
        self._elenco: List[Jogador] = []  # Todos os jogadores
        self._titulares: List[Jogador] = []  # 5 titulares
        self._reservas: List[Jogador] = []  # Reservas
        self._tatica = TaticaTime()
        self._eventos = GerenciadorEventos()
        self._timeouts_restantes = 6
        self._desafios_restantes = 1

        # Estatísticas de temporada
        self._vitorias = 0
        self._derrotas = 0
        self._titulos = 0

    # ==================== PROPRIEDADES ====================

    @property
    def nome(self) -> str:
        return self._nome

    @property
    def registro(self) -> str:
        return self._registro

    @property
    def elenco(self) -> List[Jogador]:
        return self._elenco

    @property
    def titulares(self) -> List[Jogador]:
        return self._titulares

    @property
    def reservas(self) -> List[Jogador]:
        return self._reservas

    @property
    def todos_jogadores(self) -> List[Jogador]:
        return self._titulares + self._reservas

    @property
    def tatica(self) -> TaticaTime:
        return self._tatica

    @property
    def eventos(self) -> GerenciadorEventos:
        return self._eventos

    @property
    def timeouts_restantes(self) -> int:
        return self._timeouts_restantes

    @property
    def vitorias(self) -> int:
        return self._vitorias

    @property
    def derrotas(self) -> int:
        return self._derrotas

    @property
    def titulos(self) -> int:
        return self._titulos

    @property
    def aproveitamento(self) -> float:
        total = self._vitorias + self._derrotas
        return round(self._vitorias / total * 100, 1) if total > 0 else 0.0

    # ==================== GESTÃO DE ELENCO ====================

    def adicionar_jogador(self, jogador: Jogador) -> bool:
        """Adiciona jogador ao elenco."""
        if len(self._elenco) >= self.MAX_JOGADORES:
            raise ValueError(f"Elenco cheio (máx. {self.MAX_JOGADORES} jogadores)")

        if any(j.numero == jogador.numero for j in self._elenco):
            raise ValueError(f"Número {jogador.numero} já está em uso")

        self._elenco.append(jogador)

        # Auto-atribuir se tiver vaga de titular
        if len(self._titulares) < 5:
            self._definir_titular(jogador)
        else:
            self._reservas.append(jogador)
            jogador.status = StatusJogador.BANCO

        return True

    def remover_jogador(self, jogador: Jogador) -> bool:
        """Remove jogador do elenco."""
        if jogador in self._titulares:
            self._titulares.remove(jogador)
            # Promover reserva se houver
            if self._reservas:
                proximo = self._reservas.pop(0)
                self._definir_titular(proximo)
        elif jogador in self._reservas:
            self._reservas.remove(jogador)

        if jogador in self._elenco:
            self._elenco.remove(jogador)
        return True

    def _definir_titular(self, jogador: Jogador) -> None:
        """Define jogador como titular."""
        if len(self._titulares) >= 5:
            raise ValueError("Já existem 5 titulares")
        self._titulares.append(jogador)
        jogador.status = StatusJogador.QUADRA
        if jogador in self._reservas:
            self._reservas.remove(jogador)

    def definir_titulares(self, jogadores: List[Jogador]) -> None:
        """Define os 5 titulares."""
        if len(jogadores) != 5:
            raise ValueError("Precisa ter exatamente 5 titulares")

        # Validar posições
        posicoes = [j.posicao for j in jogadores]
        if Posicao.ARMADOR not in posicoes:
            raise ValueError("Time precisa de pelo menos 1 Armador")
        if Posicao.ALA not in posicoes:
            raise ValueError("Time precisa de pelo menos 1 Ala")
        if Posicao.PIVO not in posicoes:
            raise ValueError("Time precisa de pelo menos 1 Pivô")

        self._titulares = jogadores
        self._reservas = [j for j in self._elenco if j not in self._titulares]

        for j in self._titulares:
            j.status = StatusJogador.QUADRA
        for j in self._reservas:
            j.status = StatusJogador.BANCO

    def listar_jogadores(self) -> List[Jogador]:
        """Retorna jogadores em quadra (para compatibilidade)."""
        return [j for j in self._titulares if j.pode_jogar]

    # ==================== VALIDAÇÃO ====================

    def validar_time(self) -> bool:
        """Valida se o time pode jogar."""
        if len(self._titulares) != 5:
            raise ValueError("Time precisa ter exatamente 5 titulares")

        posicoes = [j.posicao for j in self._titulares]
        if Posicao.ARMADOR not in posicoes:
            raise ValueError("Time precisa de pelo menos 1 Armador")
        if Posicao.ALA not in posicoes:
            raise ValueError("Time precisa de pelo menos 1 Ala")
        if Posicao.PIVO not in posicoes:
            raise ValueError("Time precisa de pelo menos 1 Pivô")

        # Verificar se titulares podem jogar
        aptos = [j for j in self._titulares if j.pode_jogar]
        if len(aptos) < 5:
            raise ValueError("Menos de 5 titulares aptos a jogar")

        return True

    def validar_elenco_completo(self) -> List[str]:
        """Retorna lista de problemas no elenco."""
        problemas = []
        if len(self._titulares) != 5:
            problemas.append(f"Titulares: {len(self._titulares)}/5")
        if len(self._elenco) < 10:
            problemas.append(f"Elenco curto: {len(self._elenco)}/15")
        return problemas

    # ==================== SUBSTITUIÇÕES ====================

    def substituir(self, sai: Jogador, entra: Jogador) -> bool:
        """Realiza substituição."""
        if sai not in self._titulares:
            raise ValueError("Jogador que sai não é titular")
        if entra not in self._reservas:
            raise ValueError("Jogador que entra não é reserva")
        if not entra.disponivel:
            raise ValueError("Jogador reserva não pode jogar (lesionado/fadiga/faltas)")

        # Processar
        sai.sair_quadra()
        entra.entrar_quadra()

        # Trocar nas listas
        idx = self._titulares.index(sai)
        self._titulares[idx] = entra
        self._reservas.remove(entra)
        self._reservas.append(sai)

        # Registrar evento
        self._eventos.registrar(Evento(
            tipo=TipoEvento.SUBSTITUICAO,
            quarto=0,  # Será atualizado pela partida
            tempo_restante="00:00",
            time_id="",  # Será preenchido
            jogador_id=sai.nome,
            jogador_nome=f"{sai.nome} → {entra.nome}",
            descricao=f"Substituição: {sai.nome} sai, {entra.nome} entra"
        ))

        return True

    def auto_substituir(self, jogador_cansado: Jogador) -> Optional[Jogador]:
        """Tenta substituição automática por fadiga/faltas."""
        if jogador_cansado not in self._titulares:
            return None

        # Buscar reserva da mesma posição
        for reserva in self._reservas:
            if reserva.posicao == jogador_cansado.posicao and reserva.disponivel:
                self.substituir(jogador_cansado, reserva)
                return reserva

        # Buscar qualquer reserva apta
        for reserva in self._reservas:
            if reserva.disponivel:
                self.substituir(jogador_cansado, reserva)
                return reserva

        return None

    def verificar_substituicoes_necessarias(self) -> List[Jogador]:
        """Retorna titulares que precisam ser substituídos."""
        precisam = []
        for j in self._titulares:
            if j.fadiga > 80 or j.stats.faltas_pessoais >= 4 or not j.pode_jogar:
                precisam.append(j)
        return precisam

    # ==================== TÁTICAS ====================

    def definir_esquema_ofensivo(self, esquema: EsquemaOfensivo) -> None:
        self._tatica.esquema_ofensivo = esquema

    def definir_esquema_defensivo(self, esquema: EsquemaDefensivo) -> None:
        self._tatica.esquema_defensivo = esquema

    def ajustar_ritmo(self, valor: int) -> None:
        self._tatica.ritmo = max(0, min(100, valor))

    def solicitar_tempo(self) -> bool:
        if self._timeouts_restantes > 0:
            self._timeouts_restantes -= 1
            return True
        return False

    def desafiar_lance(self) -> bool:
        if self._desafios_restantes > 0:
            self._desafios_restantes -= 1
            return True
        return False

    # ==================== SIMULAÇÃO DE AÇÕES ====================

    def escolher_arremessador(self, tipo: str = "geral") -> Optional[Jogador]:
        """Escolhe quem vai arremessar baseado em táticas e habilidades."""
        candidatos = [j for j in self._titulares if j.pode_jogar]
        if not candidatos:
            return None

        if tipo == "3":
            # Priorizar bons arremessadores de 3
            candidatos.sort(key=lambda j: j.get_habilidade_efetiva(Atributo.ARREMESSO_3), reverse=True)
        elif tipo == "interior":
            # Priorizar jogo interior
            candidatos.sort(key=lambda j: j.get_habilidade_efetiva(Atributo.LAYUP) + j.get_habilidade_efetiva(Atributo.FORCA), reverse=True)
        elif tipo == "transicao":
            # Priorizar velocidade
            candidatos.sort(key=lambda j: j.get_habilidade_efetiva(Atributo.VELOCIDADE), reverse=True)
        else:
            # Ponderado por overall e fadiga
            candidatos.sort(key=lambda j: j.overall * (100 - j.fadiga) / 100, reverse=True)

        # Adicionar aleatoriedade ponderada
        pesos = [max(1, 100 - i * 15) for i in range(len(candidatos))]
        return random.choices(candidatos, weights=pesos)[0]

    def escolher_passador(self, excluir: Optional[Jogador] = None) -> Optional[Jogador]:
        """Escolhe quem dá o passe: sorteio ponderado pela visão de jogo (armadores pesam mais)."""
        candidatos = [j for j in self._titulares if j.pode_jogar and j is not excluir]
        if not candidatos:
            return None
        bonus = {Posicao.ARMADOR: 1.3, Posicao.ALA: 1.0, Posicao.PIVO: 0.8}
        pesos = [max(1.0, j.get_habilidade_efetiva(Atributo.PASSE) - 25) ** 2.0 * bonus.get(j.posicao, 1.0)
                 for j in candidatos]
        return random.choices(candidatos, weights=pesos)[0]

    def escolher_reboteiro(self, ofensivo: bool = False) -> Optional[Jogador]:
        """Escolhe quem disputa rebote."""
        candidatos = [j for j in self._titulares if j.pode_jogar]
        if not candidatos:
            return None

        if ofensivo:
            attr = Atributo.SALTO
        else:
            attr = Atributo.INTERIOR

        candidatos.sort(key=lambda j: j.get_habilidade_efetiva(attr) + j.get_habilidade_efetiva(Atributo.FORCA), reverse=True)
        pesos = [max(1, 100 - i * 10) for i in range(len(candidatos))]
        return random.choices(candidatos, weights=pesos)[0]

    def escolher_defensor(self, adversario: Jogador) -> Optional[Jogador]:
        """Escolhe defensor para marcação individual."""
        # Tentar matchup por posição
        mesmos = [j for j in self._titulares if j.posicao == adversario.posicao and j.pode_jogar]
        if mesmos:
            return max(mesmos, key=lambda j: j.get_habilidade_efetiva(Atributo.PERIMETRO) + j.get_habilidade_efetiva(Atributo.INTERIOR))

        # Fallback: melhor defensor disponível
        candidatos = [j for j in self._titulares if j.pode_jogar]
        if candidatos:
            return max(candidatos, key=lambda j: j.get_habilidade_efetiva(Atributo.PERIMETRO) + j.get_habilidade_efetiva(Atributo.ROUBO))
        return None

    # ==================== FIM DE QUARTO/PARTIDA ====================

    def processar_fim_quarto(self) -> None:
        """Processa recuperação de fadiga, lesões, etc."""
        for jogador in self.todos_jogadores:
            jogador.processar_fim_quarto()

        # Verificar substituições necessárias
        for cansado in self.verificar_substituicoes_necessarias():
            self.auto_substituir(cansado)

    def zerar_stats_jogo(self) -> None:
        for jogador in self.todos_jogadores:
            jogador.zerar_stats_jogo()

    def registrar_vitoria(self) -> None:
        self._vitorias += 1

    def registrar_derrota(self) -> None:
        self._derrotas += 1

    def adicionar_titulo(self) -> None:
        self._titulos += 1
        for j in self._elenco:
            j.adicionar_titulo()

    # ==================== REPR ====================

    def get_nome(self) -> str:
        return self._nome

    def __str__(self) -> str:
        return f"Técnico: {self._nome} | {self._vitorias}-{self._derrotas} | Elenco: {len(self._elenco)}"

    def __repr__(self) -> str:
        return f"Tecnico(nome={self._nome!r}, vitorias={self._vitorias}, derrotas={self._derrotas})"