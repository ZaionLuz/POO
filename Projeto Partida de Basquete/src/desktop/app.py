"""PyGame Desktop Application for Basketball Simulator."""

import pygame
import sys
from typing import Optional, Dict, List, Tuple
from dataclasses import dataclass
from enum import Enum

from src.simulation.engine import SimulationEngine, GameConfig
from src.simulation.play_by_play import PlayByPlayEngine, PlayType
from src.tecnico import Tecnico
from src.jogador import Armador, Ala, Pivo
from src.atributos import Atributo


# Colors
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
ORANGE = (230, 126, 34)
DARK_BLUE = (44, 62, 80)
GOLD = (243, 156, 18)
GREEN = (39, 174, 96)
RED = (192, 57, 43)
GRAY = (127, 140, 141)
LIGHT_GRAY = (189, 195, 199)
DARK_GRAY = (52, 73, 94)
COURT_GREEN = (0, 100, 0)
COURT_LIGHT = (0, 128, 0)


class GameState(Enum):
    MENU = "menu"
    TEAM_SELECT = "team_select"
    PLAYING = "playing"
    PAUSED = "paused"
    GAME_OVER = "game_over"
    SETTINGS = "settings"


@dataclass
class Button:
    rect: pygame.Rect
    text: str
    color: Tuple[int, int, int] = DARK_BLUE
    hover_color: Tuple[int, int, int] = ORANGE
    text_color: Tuple[int, int, int] = WHITE
    font_size: int = 24
    enabled: bool = True

    def draw(self, surface: pygame.Surface, font: pygame.font.Font, mouse_pos: Tuple[int, int]) -> None:
        is_hovered = self.rect.collidepoint(mouse_pos) and self.enabled
        color = self.hover_color if is_hovered else self.color
        if not self.enabled:
            color = GRAY

        pygame.draw.rect(surface, color, self.rect, border_radius=8)
        pygame.draw.rect(surface, WHITE if is_hovered else GRAY, self.rect, 2, border_radius=8)

        text_surf = font.render(self.text, True, self.text_color)
        text_rect = text_surf.get_rect(center=self.rect.center)
        surface.blit(text_surf, text_rect)

    def is_clicked(self, pos: Tuple[int, int]) -> bool:
        return self.enabled and self.rect.collidepoint(pos)


class BasketballDesktopApp:
    """Main PyGame desktop application."""

    def __init__(self, width: int = 1280, height: int = 720):
        pygame.init()
        pygame.display.set_caption("🏀 Basketball Simulator Pro - Desktop Edition")

        self.width = width
        self.height = height
        self.screen = pygame.display.set_mode((width, height))
        self.clock = pygame.time.Clock()
        self.running = True

        # Fonts
        self.font_large = pygame.font.Font(None, 48)
        self.font_medium = pygame.font.Font(None, 32)
        self.font_small = pygame.font.Font(None, 24)
        self.font_tiny = pygame.font.Font(None, 18)

        # State
        self.state = GameState.MENU
        self.engine: Optional[SimulationEngine] = None
        self.current_game: Optional[PlayByPlayEngine] = None
        self.home_coach: Optional[Tecnico] = None
        self.away_coach: Optional[Tecnico] = None
        self.home_team_id: int = 1
        self.away_team_id: int = 2
        self.home_court: bool = True
        self.is_simulating = False
        self.auto_simulate = False
        self.simulation_speed = 1.0  # plays per frame

        # UI Elements
        self.buttons: Dict[str, List[Button]] = {}
        self._create_menu_buttons()
        self._create_team_select_buttons()
        self._create_game_buttons()

        # Game data
        self.teams_data: List[Dict] = []
        self.play_by_play_log: List[str] = []
        self.current_quarter = 1
        self.time_remaining = 720
        self.home_score = 0
        self.away_score = 0
        self.home_possession = True
        self.shot_clock = 24.0

        # Court rendering
        self.court_offset_x = 100
        self.court_offset_y = 150
        self.court_width = 800
        self.court_height = 450

    def _create_menu_buttons(self) -> None:
        btn_width, btn_height = 300, 60
        start_y = 250
        spacing = 80
        center_x = self.width // 2 - btn_width // 2

        self.buttons["menu"] = [
            Button(pygame.Rect(center_x, start_y + i * spacing, btn_width, btn_height), text)
            for i, text in enumerate([
                "🎮 Novo Jogo Rápido",
                "🏀 Gerenciar Times",
                "🏆 Modo Liga/Temporada",
                "👥 Jogadores & Elencos",
                "⚙️ Configurações",
                "🚪 Sair"
            ])
        ]

    def _create_team_select_buttons(self) -> None:
        btn_width, btn_height = 250, 50
        center_x = self.width // 2 - btn_width // 2

        self.buttons["team_select"] = [
            Button(pygame.Rect(center_x, 150, btn_width, btn_height), "Time da Casa: LAL", font_size=20),
            Button(pygame.Rect(center_x, 220, btn_width, btn_height), "Time Visitante: BOS", font_size=20),
            Button(pygame.Rect(center_x, 300, btn_width, btn_height), "✅ Iniciar Jogo", color=GREEN, font_size=24),
            Button(pygame.Rect(center_x, 370, btn_width, btn_height), "⬅️ Voltar", font_size=20),
        ]

    def _create_game_buttons(self) -> None:
        btn_width, btn_height = 160, 45
        y_pos = self.height - 80

        self.buttons["game"] = [
            Button(pygame.Rect(50, y_pos, btn_width, btn_height), "⏸️ Pausar", color=ORANGE),
            Button(pygame.Rect(230, y_pos, btn_width, btn_height), "▶️ Próxima", color=GREEN),
            Button(pygame.Rect(410, y_pos, btn_width, btn_height), "⏩ Quarto", color=DARK_BLUE),
            Button(pygame.Rect(590, y_pos, btn_width, btn_height), "🏁 Jogo Todo", color=DARK_BLUE),
            Button(pygame.Rect(770, y_pos, btn_width, btn_height), "💾 Salvar", color=DARK_BLUE),
            Button(pygame.Rect(950, y_pos, btn_width, btn_height), "📊 Box Score", color=DARK_BLUE),
            Button(pygame.Rect(1130, y_pos, btn_width, btn_height), "⬅️ Menu", color=RED),
        ]

    def run(self) -> None:
        """Main game loop."""
        while self.running:
            self._handle_events()
            self._update()
            self._render()
            self.clock.tick(60)

        pygame.quit()
        sys.exit()

    def _handle_events(self) -> None:
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._handle_click(mouse_pos)

            elif event.type == pygame.KEYDOWN:
                self._handle_key(event.key)

        # Update button hover states
        for btn_list in self.buttons.values():
            for btn in btn_list:
                btn.enabled = True  # Could add logic to disable based on state

    def _handle_click(self, pos: Tuple[int, int]) -> None:
        current_buttons = self.buttons.get(self.state.value, [])

        for i, btn in enumerate(current_buttons):
            if btn.is_clicked(pos):
                self._on_button_click(btn, i)
                break

    def _handle_key(self, key: int) -> None:
        if key == pygame.K_ESCAPE:
            if self.state == GameState.PLAYING or self.state == GameState.PAUSED:
                self.state = GameState.MENU
            elif self.state == GameState.TEAM_SELECT:
                self.state = GameState.MENU
            else:
                self.running = False

        elif key == pygame.K_SPACE and self.state == GameState.PLAYING:
            self.is_simulating = not self.is_simulating

        elif key == pygame.K_RIGHT and self.state == GameState.PLAYING and not self.is_simulating:
            self._simulate_single_play()

        elif key == pygame.K_F5 and self.state == GameState.PLAYING:
            self.auto_simulate = True
            self.is_simulating = True

        elif key == pygame.K_F6 and self.state == GameState.PLAYING:
            self._simulate_full_game()

        elif key == pygame.K_s and pygame.key.get_mods() & pygame.KMOD_CTRL:
            self._save_game()

    def _on_button_click(self, btn: Button, index: int) -> None:
        if self.state == GameState.MENU:
            actions = [
                lambda: setattr(self, 'state', GameState.TEAM_SELECT),
                lambda: setattr(self, 'state', GameState.TEAM_SELECT),  # Teams mgmt
                lambda: setattr(self, 'state', GameState.TEAM_SELECT),  # League
                lambda: setattr(self, 'state', GameState.TEAM_SELECT),  # Players
                lambda: setattr(self, 'state', GameState.SETTINGS),
                lambda: setattr(self, 'running', False),
            ]
            if index < len(actions):
                actions[index]()

        elif self.state == GameState.TEAM_SELECT:
            if index == 2:  # Start game
                self._start_new_game()
            elif index == 3:  # Back
                self.state = GameState.MENU

        elif self.state == GameState.PLAYING:
            if index == 0:  # Pause
                self.is_simulating = not self.is_simulating
            elif index == 1:  # Next play
                self._simulate_single_play()
            elif index == 2:  # Simulate quarter
                self.auto_simulate = True
                self.is_simulating = True
            elif index == 3:  # Simulate full game
                self._simulate_full_game()
            elif index == 4:  # Save
                self._save_game()
            elif index == 5:  # Box score
                self._show_box_score()
            elif index == 6:  # Back to menu
                self.state = GameState.MENU

    def _start_new_game(self) -> None:
        """Initialize and start a new game."""
        # Create engine
        config = GameConfig(
            quarter_length=12,
            enable_momentum=True,
            enable_fatigue=True,
            enable_injuries=True,
        )
        self.engine = SimulationEngine(config)

        # Create sample teams (in real app, load from database)
        self.home_coach = self._create_sample_team("Lakers", "LAL", True)
        self.away_coach = self._create_sample_team("Celtics", "BOS", False)

        # Reset coaches
        self.home_coach.zerar_stats_jogo()
        self.away_coach.zerar_stats_jogo()

        # Create play-by-play engine
        self.current_game = PlayByPlayEngine(
            self.home_coach, self.away_coach, self.home_court,
            callbacks=self.engine.callbacks
        )

        # Reset game state
        self.play_by_play_log = []
        self.current_quarter = 1
        self.time_remaining = 720
        self.home_score = 0
        self.away_score = 0
        self.home_possession = True
        self.shot_clock = 24.0

        self.state = GameState.PLAYING
        self.is_simulating = False
        self.auto_simulate = False

    def _create_sample_team(self, name: str, abbr: str, is_home: bool) -> Tecnico:
        """Create a sample team for testing."""
        coach = Tecnico(f"{name} Coach")

        # Create 5 starters with varied positions
        players_data = [
            ("Player 1", 1, Armador, {"arremesso_3": 85, "passe": 80, "manejo": 90, "velocidade": 85}),
            ("Player 2", 2, Ala, {"arremesso_2": 80, "arremesso_3": 75, "layup": 85, "perimetro": 75}),
            ("Player 3", 3, Ala, {"arremesso_2": 78, "arremesso_3": 70, "layup": 80, "salto": 82}),
            ("Player 4", 4, Ala, {"arremesso_2": 75, "interior": 80, "forca": 85, "rebote_ofensivo": 78}),
            ("Player 5", 5, Pivo, {"layup": 90, "interior": 88, "toco": 85, "forca": 90, "salto": 80}),
        ]

        for p_name, p_num, p_class, attrs in players_data:
            player = p_class(p_name, p_num)
            for attr_name, value in attrs.items():
                try:
                    attr_enum = Atributo(attr_name)
                    player._habilidades.set(attr_enum, value)
                except ValueError:
                    pass
            coach.adicionar_jogador(player)

        return coach

    def _simulate_single_play(self) -> None:
        """Simulate one possession."""
        if not self.current_game or self.current_game.state.time_remaining <= 0:
            return

        play_type = self.current_game._choose_play_type()
        result = self.current_game._simulate_possession(play_type)

        # Update state
        self.current_quarter = self.current_game.state.quarter
        self.time_remaining = self.current_game.state.time_remaining
        self.home_score = self.current_game.state.home_score
        self.away_score = self.current_game.state.away_score
        self.home_possession = self.current_game.state.home_possession
        self.shot_clock = self.current_game.state.shot_clock

        # Add to log
        self.play_by_play_log.insert(0, f"Q{self.current_quarter} {self._format_time(self.time_remaining)} | "
                                         f"{'HOME' if self.home_possession else 'AWAY'} | {result.description}")

        # Keep last 50 plays
        if len(self.play_by_play_log) > 50:
            self.play_by_play_log = self.play_by_play_log[:50]

        # Check quarter end
        if self.current_game.state.time_remaining <= 0:
            self._handle_quarter_end()

    def _simulate_full_game(self) -> None:
        """Simulate entire game at once."""
        if not self.current_game:
            return

        result = self.current_game.simulate_game()

        self.home_score = result["home_score"]
        self.away_score = result["away_score"]
        self.play_by_play_log = [str(e) for e in result["play_by_play"]]

        self._show_game_result(result)
        self.auto_simulate = False
        self.is_simulating = False

    def _handle_quarter_end(self) -> None:
        """Handle end of quarter."""
        quarter = self.current_game.state.quarter

        if quarter < 4:
            # Continue to next quarter (handled by engine)
            pass
        elif self.current_game.state.home_score == self.current_game.state.away_score:
            # Overtime
            pass
        else:
            # Game over
            result = {
                "home_score": self.current_game.state.home_score,
                "away_score": self.current_game.state.away_score,
                "winner": self.home_coach.nome if self.current_game.state.home_score > self.current_game.state.away_score else self.away_coach.nome,
                "stats": self.current_game._get_final_stats(),
                "play_by_play": self.current_game._get_play_by_play_summary(),
                "momentum_summary": self.current_game.momentum.get_momentum_summary(),
            }
            self._show_game_result(result)

    def _show_game_result(self, result: dict) -> None:
        """Show game result dialog."""
        winner = result["winner"]
        home_score = result["home_score"]
        away_score = result["away_score"]
        mvp = result.get("mvp", "N/A")

        # Create a simple overlay
        overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 200))

        font_big = pygame.font.Font(None, 64)
        font_med = pygame.font.Font(None, 36)

        text1 = font_big.render("🏁 FIM DE JOGO!", True, GOLD)
        text2 = font_med.render(f"{self.home_coach.nome} {home_score} x {away_score} {self.away_coach.nome}", True, WHITE)
        text3 = font_med.render(f"🏆 Vencedor: {winner}", True, GREEN)
        text4 = font_med.render(f"🏅 MVP: {mvp}", True, GOLD)
        text5 = font_med.render("Pressione ESPAÇO para continuar", True, LIGHT_GRAY)

        overlay.blit(text1, (self.width//2 - text1.get_width()//2, 200))
        overlay.blit(text2, (self.width//2 - text2.get_width()//2, 280))
        overlay.blit(text3, (self.width//2 - text3.get_width()//2, 330))
        overlay.blit(text4, (self.width//2 - text4.get_width()//2, 380))
        overlay.blit(text5, (self.width//2 - text5.get_width()//2, 480))

        self.screen.blit(overlay, (0, 0))
        pygame.display.flip()

        # Wait for key press
        waiting = True
        while waiting:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                    waiting = False
                elif event.type == pygame.KEYDOWN:
                    waiting = False
                    self.state = GameState.MENU

    def _show_box_score(self) -> None:
        """Show box score overlay."""
        if not self.current_game:
            return

        stats = self.current_game._get_final_stats()

        overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 220))

        y = 50
        for side in ["home", "away"]:
            team_name = self.home_coach.nome if side == "home" else self.away_coach.nome
            color = GREEN if side == "home" else ORANGE

            title = self.font_medium.render(f"{team_name}", True, color)
            overlay.blit(title, (self.width//2 - title.get_width()//2, y))
            y += 40

            for player in stats[side]["players"]:
                p_text = self.font_small.render(
                    f"#{player['number']} {player['name']}: {player['pts']}pts {player['reb']}reb {player['ast']}ast",
                    True, WHITE
                )
                overlay.blit(p_text, (100, y))
                y += 25

            y += 20

        close_text = self.font_small.render("Pressione ESC para fechar", True, LIGHT_GRAY)
        overlay.blit(close_text, (self.width//2 - close_text.get_width()//2, self.height - 50))

        self.screen.blit(overlay, (0, 0))
        pygame.display.flip()

        waiting = True
        while waiting:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                    waiting = False
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    waiting = False

    def _save_game(self) -> None:
        """Save current game state."""
        # In a real app, serialize to JSON/database
        pass

    def _update(self) -> None:
        """Update game logic."""
        if self.state == GameState.PLAYING and self.is_simulating and self.current_game:
            if self.auto_simulate:
                # Simulate multiple plays per frame for speed
                for _ in range(int(self.simulation_speed * 10)):
                    if self.current_game.state.time_remaining > 0:
                        self._simulate_single_play()
                    else:
                        break
            else:
                # Single step mode handled by key press
                pass

    def _render(self) -> None:
        """Render current frame."""
        self.screen.fill(DARK_BLUE)

        if self.state == GameState.MENU:
            self._render_menu()
        elif self.state == GameState.TEAM_SELECT:
            self._render_team_select()
        elif self.state in (GameState.PLAYING, GameState.PAUSED):
            self._render_game()

        pygame.display.flip()

    def _render_menu(self) -> None:
        """Render main menu."""
        # Title
        title = self.font_large.render("🏀 Basketball Simulator Pro", True, ORANGE)
        subtitle = self.font_medium.render("Professional Basketball Simulation", True, GOLD)
        self.screen.blit(title, (self.width//2 - title.get_width()//2, 80))
        self.screen.blit(subtitle, (self.width//2 - subtitle.get_width()//2, 140))

        # Buttons
        mouse_pos = pygame.mouse.get_pos()
        for btn in self.buttons["menu"]:
            btn.draw(self.screen, self.font_medium, mouse_pos)

        # Version
        version = self.font_tiny.render("v2.0.0 - Desktop Edition", True, GRAY)
        self.screen.blit(version, (self.width - version.get_width() - 20, self.height - 30))

    def _render_team_select(self) -> None:
        """Render team selection screen."""
        title = self.font_large.render("🎮 Configurar Jogo Rápido", True, ORANGE)
        self.screen.blit(title, (self.width//2 - title.get_width()//2, 50))

        mouse_pos = pygame.mouse.get_pos()
        for btn in self.buttons["team_select"]:
            btn.draw(self.screen, self.font_medium, mouse_pos)

    def _render_game(self) -> None:
        """Render game screen."""
        # Scoreboard at top
        self._render_scoreboard()

        # Court in middle
        self._render_court()

        # Play-by-play log on right
        self._render_play_by_play()

        # Momentum bars
        self._render_momentum()

        # Control buttons at bottom
        mouse_pos = pygame.mouse.get_pos()
        for btn in self.buttons["game"]:
            btn.draw(self.screen, self.font_small, mouse_pos)

        # Status indicator
        status_text = "🔴 AO VIVO" if self.is_simulating else "⏸️ PAUSADO"
        status_color = GREEN if self.is_simulating else ORANGE
        status = self.font_small.render(status_text, True, status_color)
        self.screen.blit(status, (self.width - status.get_width() - 20, 20))

    def _render_scoreboard(self) -> None:
        """Render scoreboard at top."""
        # Background
        pygame.draw.rect(self.screen, DARK_GRAY, (0, 0, self.width, 120))
        pygame.draw.line(self.screen, ORANGE, (0, 120), (self.width, 120), 3)

        # Home team
        home_name = self.font_medium.render(self.home_coach.nome if self.home_coach else "HOME", True, GREEN)
        home_score = self.font_large.render(str(self.home_score), True, WHITE)
        self.screen.blit(home_name, (50, 20))
        self.screen.blit(home_score, (50, 60))

        # Quarter & Time
        quarter_text = self.font_medium.render(f"Q{self.current_quarter}", True, GOLD)
        time_text = self.font_large.render(self._format_time(self.time_remaining), True, WHITE)
        self.screen.blit(quarter_text, (self.width//2 - quarter_text.get_width()//2, 20))
        self.screen.blit(time_text, (self.width//2 - time_text.get_width()//2, 60))

        # Possession indicator
        pos_text = "●" if self.home_possession else "○"
        pos_color = GREEN if self.home_possession else ORANGE
        pos_surf = self.font_large.render(pos_text, True, pos_color)
        self.screen.blit(pos_surf, (self.width//2 - 30, 60))

        # Shot clock
        sc_text = self.font_small.render(f"Shot Clock: {self.shot_clock:.1f}s", True, LIGHT_GRAY)
        self.screen.blit(sc_text, (self.width//2 - sc_text.get_width()//2, 100))

        # Away team
        away_name = self.font_medium.render(self.away_coach.nome if self.away_coach else "AWAY", True, ORANGE)
        away_score = self.font_large.render(str(self.away_score), True, WHITE)
        self.screen.blit(away_name, (self.width - away_name.get_width() - 50, 20))
        self.screen.blit(away_score, (self.width - away_score.get_width() - 50, 60))

    def _render_court(self) -> None:
        """Render basketball court with players."""
        # Court background
        court_rect = pygame.Rect(
            self.court_offset_x, self.court_offset_y,
            self.court_width, self.court_height
        )
        pygame.draw.rect(self.screen, COURT_GREEN, court_rect)
        pygame.draw.rect(self.screen, WHITE, court_rect, 3)

        # Center line
        cx = self.court_offset_x + self.court_width // 2
        cy = self.court_offset_y + self.court_height // 2
        pygame.draw.line(self.screen, WHITE, (cx, self.court_offset_y), (cx, self.court_offset_y + self.court_height), 2)

        # Center circle
        pygame.draw.circle(self.screen, WHITE, (cx, cy), 60, 2)

        # Three-point lines (simplified)
        # Home side (bottom)
        pygame.draw.arc(self.screen, WHITE,
                       (cx - 200, self.court_offset_y + self.court_height - 200, 400, 200),
                       0, 3.14159, 2)
        # Away side (top)
        pygame.draw.arc(self.screen, WHITE,
                       (cx - 200, self.court_offset_y, 400, 200),
                       3.14159, 2 * 3.14159, 2)

        # Paint areas (key)
        paint_width = 160
        paint_height = 190
        # Home paint
        pygame.draw.rect(self.screen, (0, 80, 0),
                        (cx - paint_width//2, self.court_offset_y + self.court_height - paint_height,
                         paint_width, paint_height), 2)
        # Away paint
        pygame.draw.rect(self.screen, (0, 80, 0),
                        (cx - paint_width//2, self.court_offset_y,
                         paint_width, paint_height), 2)

        # Baskets
        basket_y_home = self.court_offset_y + self.court_height - 30
        basket_y_away = self.court_offset_y + 30
        pygame.draw.circle(self.screen, ORANGE, (cx, basket_y_home), 15, 3)
        pygame.draw.circle(self.screen, ORANGE, (cx, basket_y_away), 15, 3)

        # Draw 5 players per team (simplified positions)
        self._draw_players(cx, cy)

    def _draw_players(self, cx: int, cy: int) -> None:
        """Draw player positions on court."""
        if not self.current_game:
            return

        # Simple formation: 2 guards, 2 forwards, 1 center
        home_positions = [
            (cx - 150, cy + 100),   # PG
            (cx + 150, cy + 100),   # SG
            (cx - 100, cy + 50),    # SF
            (cx + 100, cy + 50),    # PF
            (cx, cy + 150),         # C
        ]
        away_positions = [
            (cx - 150, cy - 100),
            (cx + 150, cy - 100),
            (cx - 100, cy - 50),
            (cx + 100, cy - 50),
            (cx, cy - 150),
        ]

        # Home players (green)
        for i, (x, y) in enumerate(home_positions):
            pygame.draw.circle(self.screen, GREEN, (x, y), 12)
            pygame.draw.circle(self.screen, WHITE, (x, y), 12, 2)
            num = self.font_tiny.render(str(i + 1), True, WHITE)
            self.screen.blit(num, (x - num.get_width()//2, y - num.get_height()//2))

        # Away players (orange/red)
        for i, (x, y) in enumerate(away_positions):
            pygame.draw.circle(self.screen, ORANGE, (x, y), 12)
            pygame.draw.circle(self.screen, WHITE, (x, y), 12, 2)
            num = self.font_tiny.render(str(i + 1), True, WHITE)
            self.screen.blit(num, (x - num.get_width()//2, y - num.get_height()//2))

        # Ball
        if self.home_possession:
            ball_x, ball_y = home_positions[0]  # PG has ball
        else:
            ball_x, ball_y = away_positions[0]
        pygame.draw.circle(self.screen, ORANGE, (ball_x, ball_y - 20), 8)
        pygame.draw.circle(self.screen, BLACK, (ball_x, ball_y - 20), 8, 1)

    def _render_play_by_play(self) -> None:
        """Render play-by-play log on right side."""
        log_x = self.court_offset_x + self.court_width + 20
        log_width = self.width - log_x - 20
        log_height = self.court_height

        # Background
        pygame.draw.rect(self.screen, DARK_GRAY, (log_x, self.court_offset_y, log_width, log_height))
        pygame.draw.rect(self.screen, GRAY, (log_x, self.court_offset_y, log_width, log_height), 1)

        # Title
        title = self.font_small.render("📋 Play-by-Play", True, GOLD)
        self.screen.blit(title, (log_x + 10, self.court_offset_y + 10))

        # Log entries
        y = self.court_offset_y + 40
        for entry in self.play_by_play_log[:20]:  # Show last 20
            color = WHITE
            if "marca" in entry or "converte" in entry:
                color = GREEN
            elif "erra" in entry or "perde" in entry:
                color = RED
            elif "rebote" in entry or "toco" in entry:
                color = GOLD

            text = self.font_tiny.render(entry[:60], True, color)
            self.screen.blit(text, (log_x + 10, y))
            y += 20

    def _render_momentum(self) -> None:
        """Render momentum bars."""
        bar_y = self.court_offset_y + self.court_height + 20
        bar_width = self.width - 40
        bar_height = 20

        # Background
        pygame.draw.rect(self.screen, DARK_GRAY, (20, bar_y, bar_width, bar_height * 2 + 10))
        pygame.draw.rect(self.screen, GRAY, (20, bar_y, bar_width, bar_height * 2 + 10), 1)

        # Home momentum (green)
        home_momentum = 0.5  # Would get from engine
        pygame.draw.rect(self.screen, GREEN, (20, bar_y, int(bar_width * home_momentum), bar_height))

        # Away momentum (orange)
        away_momentum = 0.5
        pygame.draw.rect(self.screen, ORANGE, (20, bar_y + bar_height + 5, int(bar_width * away_momentum), bar_height))

        # Labels
        home_label = self.font_tiny.render("HOME Momentum", True, GREEN)
        away_label = self.font_tiny.render("AWAY Momentum", True, ORANGE)
        self.screen.blit(home_label, (20, bar_y - 20))
        self.screen.blit(away_label, (20, bar_y + bar_height + 5 - 20))

    def _format_time(self, seconds: int) -> str:
        """Format seconds as MM:SS."""
        mins = seconds // 60
        secs = seconds % 60
        return f"{mins:02d}:{secs:02d}"


def main():
    """Entry point for desktop app."""
    app = BasketballDesktopApp()
    app.run()


if __name__ == "__main__":
    main()