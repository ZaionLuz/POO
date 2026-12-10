# Fantasy Basquete (estilo Cartola)

Jogo de fantasy em cima do simulador: cada **rodada** é um dia do calendário da temporada (os 10 times jogam uma vez).
O cartoleiro escala o time com o mercado aberto. Quando a rodada fecha, os jogos são simulados, os jogadores pontuam e os preços mudam.

| | | | |
|---|---|---|---|
| ![Login](screenshots/fantasy/01_login.png) | ![Time](screenshots/fantasy/03_time_cheio.png) | ![Mercado](screenshots/fantasy/06_mercado.png) | ![Jogador](screenshots/fantasy/07_detalhe.png) |
| ![Início](screenshots/fantasy/08_inicio.png) | ![Rodada](screenshots/fantasy/09_rodada.png) | ![Liga](screenshots/fantasy/10_liga.png) | ![Regras](screenshots/fantasy/12_regras.png) |

## Regras

- **Escalação:** 5 titulares (PG, SG, SF, PF, C) e até 3 reservas. Se um titular não entrar em quadra, o primeiro reserva que jogou (de preferência da mesma posição) entra no lugar.
- **Capitão:** pontua ×1,5.
- **Pontuação:**

  | Estatística | Pontos |
  |---|---|
  | ponto | 1 |
  | rebote | 1,2 |
  | assistência | 1,5 |
  | roubo | 3 |
  | toco | 3 |
  | erro | −1 |
  | bola de 3 (bônus) | +0,5 |
  | duplo-duplo | +2 |
  | triplo-duplo | +3 |

  Os valores ficam em `src/fantasy/rules.py`.
- **Cartoletas:** cada cartoleiro começa com C$ 100, e o custo do time não pode passar do patrimônio.
  - **Preço inicial:** vem do OVR, de ~C$ 2 a ~C$ 25.
  - **Variação:** depois de cada rodada, o preço sobe ou cai conforme a pontuação ficou acima ou abaixo do esperado, com limite de ±12% por rodada. Quem tinha jogo e não entrou perde 3%.
  - **Patrimônio:** acompanha a valorização dos jogadores escalados.
- **Status no mercado:** provável titular, reserva, pouco usado ou lesionado. Lesões duram jogos de verdade na temporada.
- **Ligas:** quem cria a liga recebe um código de 6 letras, e os amigos entram com ele. Cada liga tem ranking do campeonato e da última rodada.
- **Fim da temporada:** quando acabam a temporada regular e os playoffs, começa outra automaticamente.

## Rodar localmente

```bash
pip install -e .[dev]
FANTASY_ADMIN_KEY=troque-isto uvicorn src.web.main:app --reload
# app: http://localhost:8000/app   (no celular, na mesma rede: http://IP-DO-PC:8000/app)
```

Fechar uma rodada (simula, pontua e abre a próxima):

```bash
python -m src.fantasy rodada                       # pela linha de comando
curl -X POST -H "X-Admin-Key: troque-isto" localhost:8000/api/fantasy/admin/process-round
```

Ou automático: `FANTASY_ROUND_MINUTES=1440` fecha uma rodada por dia.

## Colocar online

A imagem Docker sobe API, dashboard e app mobile juntos:

```bash
docker build -t fantasy-basquete .
docker run -p 8000:8000 -v fantasy-data:/data \
  -e FANTASY_ADMIN_KEY=uma-chave-longa -e FANTASY_ROUND_MINUTES=1440 fantasy-basquete
```

| Variável | Para quê |
|---|---|
| `BASKETBALL_WEB_DB` | caminho do SQLite (padrão `/data/basketball_web.db`) ou URL do PostgreSQL: `postgresql+psycopg://user:senha@host/banco` |
| `FANTASY_ROUND_MINUTES` | intervalo entre rodadas (`0` = só manual) |
| `FANTASY_ADMIN_KEY` | habilita o endpoint de fechar rodada |
| `PORT` | porta (Render/Railway/Fly definem sozinhos) |

Serviços que aceitam o Dockerfile direto: Render, Railway, Fly.io e Google Cloud Run.

- **Banco:** para várias instâncias use PostgreSQL. O SQLite serve para uma instância só, com volume persistente.
- **HTTPS:** é obrigatório para o app ser instalável no celular e para o service worker funcionar. Esses serviços já entregam HTTPS.

## App mobile

O app em `src/web/mobile` é um **PWA**: no celular, abra o endereço `/app`. No Android use "Instalar app" e no iPhone "Compartilhar → Adicionar à Tela de Início". Ele abre em tela cheia, tem ícone próprio e abre offline com os últimos dados.

Para publicar na **Play Store / App Store**, empacote o mesmo app com o [Capacitor](https://capacitorjs.com):

```bash
npm create @capacitor/app fantasy-basquete -- --app-id com.seudominio.fantasy --app-name "Fantasy Basquete"
cd fantasy-basquete
# copie src/web/mobile/* para a pasta www/ e, em app.js, troque fetch("/api/fantasy"...) por
# fetch("https://SEU-SERVIDOR/api/fantasy"...)
npm install @capacitor/android @capacitor/ios
npx cap add android && npx cap add ios
npx cap open android   # gera o .aab no Android Studio
```

Para a Play Store, uma alternativa sem código nativo é um **TWA** (Trusted Web Activity) com o [Bubblewrap](https://github.com/GoogleChromeLabs/bubblewrap), apontando para o PWA já publicado.

## API

Todas as rotas ficam em `/api/fantasy`. A documentação interativa está em `/docs`.

| Método | Rota | |
|---|---|---|
| POST | `/register`, `/login`, `/logout` | conta (token Bearer) |
| GET | `/me` | patrimônio, pontos, posição, rodada aberta e jogos |
| GET | `/market?position=&sort=&search=` | mercado |
| GET | `/players/{id}/history` | pontuação e scout por rodada |
| GET/PUT | `/lineup` | escalação da rodada aberta |
| GET | `/rounds/last` | resultado da última rodada |
| GET | `/ranking` | ranking geral |
| GET/POST | `/leagues`, `/leagues/join`, `/leagues/{id}` | ligas |
| POST | `/admin/process-round` | fecha a rodada (`X-Admin-Key`) |

**Segurança:**
- Senhas guardadas com PBKDF2 (200 mil iterações).
- No banco fica só o hash do token de sessão.
- Textos dos usuários são escapados no app.

**Ainda falta para produção:**
- limite de tentativas de login;
- recuperação de senha por e-mail;
- notificação push quando a rodada fecha.

## Antes de publicar

- **Nomes da NBA:** os times usam nomes e cores reais da NBA, que são marcas registradas. Troque por times fictícios em `src/storage/seed.py` (`NBA_TEAMS`). Os jogadores já são fictícios.
- **Dinheiro real:** apostas e prêmios em dinheiro têm regras legais próprias. O jogo atual usa só moeda virtual.
