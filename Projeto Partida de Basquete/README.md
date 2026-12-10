# Basketball Simulator Pro

[![Testes](https://github.com/ZaionLuz/ProjetoCartolaNBA/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ZaionLuz/ProjetoCartolaNBA/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-green)

**Fantasy de basquete estilo Cartola + simulador de partidas jogada a jogada.**

> 🏀 **Demo online:** https://fantasy-basquete.onrender.com/app — crie uma conta, escale 5 jogadores e acompanhe as rodadas (uma nova a cada 30 min).
> No celular, use "Adicionar à tela inicial" para instalar como app.

![Jogo ao vivo](docs/screenshots/jogo_ao_vivo.gif)

<p>
<img src="docs/screenshots/fantasy/08_inicio.png" width="190">
<img src="docs/screenshots/fantasy/03_time_cheio.png" width="190">
<img src="docs/screenshots/fantasy/06_mercado.png" width="190">
<img src="docs/screenshots/fantasy/11_ranking.png" width="190">
</p>

## Destaques

- **Motor de simulação** jogada a jogada calibrado com médias reais da NBA (posses, arremessos, rebotes, faltas, rotação, lesões).
- **Fantasy** com mercado que valoriza/desvaloriza, escalação com capitão, rodadas, ligas privadas entre amigos e ranking — detalhes em [docs/FANTASY.md](docs/FANTASY.md).
- **App mobile (PWA)** instalável, funciona offline e recebe notificações push; projeto **Capacitor** para Android/iOS em `mobile-app/`.
- **App desktop (PySide6)** com jogo ao vivo animado, box score, shot chart, temporada e playoffs.
- **Backend FastAPI** com SQLite ou PostgreSQL, autenticação segura (PBKDF2, bloqueio de login, recuperação de senha por e-mail), Docker e deploy no Render.
- **86 testes automatizados** (pytest + pytest-qt) rodando no GitHub Actions.

**Stack:** Python · FastAPI · SQLAlchemy · PySide6 · Textual · JavaScript (PWA) · Docker

## Sumário

[Como funciona](#como-funciona) · [Fantasy](#fantasy) · [Instalação](#instalação) · [Como rodar](#como-rodar) · [App desktop](#app-desktop) · [Testes](#testes) · [Estrutura](#estrutura)

## Como funciona

```mermaid
flowchart LR
    M[Motor de simulação<br/>jogada a jogada] --> DB[(SQLite / PostgreSQL)]
    DB --> D[App desktop<br/>PySide6]
    DB --> T[Terminal<br/>Textual]
    DB --> API[API FastAPI]
    API --> W[Dashboard web]
    API --> F[Fantasy<br/>mercado · rodadas · ligas]
    F --> PWA[App mobile PWA<br/>+ Capacitor]
```

Cada posse é decidida pelos atributos dos jogadores: quem arremessa, de onde, a chance de converter, rebote, falta, turnover. Uma partida simulada fica perto dos números reais da NBA:

| Média por time | Simulador | NBA |
|---|---|---|
| Pontos | ~111 | ~114 |
| Arremessos de quadra | ~47% | ~47% |
| Bolas de 3 | ~35% | ~36% |
| Rebotes | ~44 | ~44 |
| Assistências | ~26 | ~27 |

O projeto começou como trabalho de **Programação Orientada a Objetos** (IFCE): o modelo do jogo usa herança, polimorfismo, composição e encapsulamento.

## Fantasy

1. Crie uma conta e ganhe **C$ 100** para montar o time.
2. Escale **5 titulares** (armador, ala-armador, ala, ala-pivô e pivô) e até 3 reservas, que entram se um titular não jogar. Escolha um **capitão**, que pontua 1,5×.
3. A rodada é simulada e cada jogador pontua pelo que fez em quadra:

| Ação | Pontos |
|---|---|
| Ponto marcado | +1 |
| Rebote | +1,2 |
| Assistência | +1,5 |
| Roubo / Toco | +3 |
| Bola de 3 | +0,5 |
| Duplo-duplo / Triplo-duplo | +2 / +3 |
| Turnover | −1 |

4. Os preços sobem ou caem conforme o desempenho, e seu patrimônio acompanha.
5. Dispute o ranking geral ou crie **ligas privadas** com código de convite para os amigos.

Regras completas, API e deploy em [docs/FANTASY.md](docs/FANTASY.md).

## Instalação

Requer Python 3.10+.

```bash
pip install -e .[desktop,dev]  # app desktop + testes (servidor apenas: pip install .[server])
python seed_db.py              # cria o banco com 10 times (use --reset para recriar)
```

## Como rodar

| Interface | Comando |
|-----------|---------|
| Desktop (PySide6) | `python desktop_main.py` (ou `basketball-desktop`) |
| Web (FastAPI) | `uvicorn src.web.main:app --reload` → http://localhost:8000 |
| Terminal (TUI) | `basketball-tui` |
| Console clássico | `python main.py` |
| Fantasy (app mobile) | servidor web acima → http://localhost:8000/app |

`seed_db.py` aceita `--db caminho.db`, `--reset` (pede confirmação; `-y` pula) e `--seed N` para elencos reproduzíveis.
A web funciona offline: Tailwind, Font Awesome, Chart.js, Alpine e fontes ficam em `src/web/static/vendor`.

## App desktop

- **Menu e dashboard** com próximos jogos, líderes e classificação.
- **Times**: cores, elenco ordenável, editor de jogador (sliders + radar), criar/editar time.
- **Jogo ao vivo**: placar estilo TV, meia-quadra 2D com tokens e bola animada, feed com ícones,
  barra de momentum, play/pause, velocidades 1x/2x/4x/instantâneo, próxima jogada,
  simular quarto/jogo, tempos e substituições.
- **Box score**: estatísticas, shot chart/mapa de calor, gráficos de placar e momentum.
- **Liga**: calendário, classificação por conferência, chave de playoffs, simular dia/semana/temporada.
- **Lesões**: acontecem durante o jogo (mais prováveis com fadiga alta) e, na temporada, tiram o jogador de 1 a 15 jogos.
- **Histórico/replays** das partidas salvas e **configurações** (duração do quarto, fadiga, lesões,
  momentum, vantagem de casa, velocidade, tema claro/escuro, tela cheia, volume).

A simulação roda em `QThread`; preferências ficam em `QSettings`; os dados e o log (`desktop.log`)
ficam na pasta de dados do usuário (sobrescreva com `BASKETBALL_DESKTOP_DATA`).

| | |
|---|---|
| ![Menu](docs/screenshots/01_menu.png) | ![Dashboard](docs/screenshots/02_dashboard.png) |
| ![Times](docs/screenshots/03_times.png) | ![Ao vivo](docs/screenshots/05_ao_vivo.png) |
| ![Box score](docs/screenshots/06_box_score.png) | ![Shot chart](docs/screenshots/07_shot_chart.png) |
| ![Temporada](docs/screenshots/09_temporada.png) | ![Playoffs](docs/screenshots/10_playoffs.png) |
| ![Configurações](docs/screenshots/12_configuracoes.png) | ![Tema claro](docs/screenshots/13_tema_claro.png) |

Os screenshots são gerados por script (banco temporário):

```bash
QT_QPA_PLATFORM=offscreen python tools/screenshots.py --gif
```

## Executável (PyInstaller)

```bash
pip install -e .[desktop,package]
python build_desktop.py              # dist/BasketballSimPro/ (pasta, abre mais rápido)
python build_desktop.py --onefile    # arquivo único
python build_desktop.py --appimage   # Linux, requer appimagetool
```

Gera `.exe` no Windows, `.app` no macOS e binário no Linux; faça o build em cada sistema.

## Pacote Python

```bash
python -m build    # gera sdist e wheel em dist/
```

## Testes

```bash
pytest             # simulação, banco, web e fluxo principal do desktop (pytest-qt)
```

Em servidores sem tela use `QT_QPA_PLATFORM=offscreen` (o `conftest.py` já define).

## Estrutura

```
src/
  jogador.py, tecnico.py, ...   modelo do jogo (POO)
  simulation/                    motor jogada a jogada, física, momentum
  storage/                       SQLAlchemy, repositórios, seed
  services/                      montagem de times, partidas e liga
  ui_desktop/                    app PySide6 (views, widgets, viewmodels, theme, assets)
  fantasy/                       fantasy: regras, mercado, rodadas, ligas
  web/                           FastAPI + templates + mobile/ (PWA do fantasy)
  tui/                           Textual
tests/                           pytest
tools/                           screenshots e geração de sons
```

## Créditos de assets

Fontes Inter e Space Grotesk (OFL), ícones Lucide (ISC) e sons próprios (CC0).
Detalhes em `src/ui_desktop/assets/LICENSES.md`.
