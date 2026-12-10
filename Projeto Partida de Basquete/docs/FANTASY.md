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
| `APP_URL` | endereço público do app, usado no link de redefinir senha (ex.: `https://fantasy.exemplo.com/app`) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | envio de e-mail (recuperar senha). Sem `SMTP_HOST` o e-mail só vai para o log |
| `VAPID_PRIVATE_KEY`, `VAPID_SUBJECT` | notificações push. Gere a chave com `python -m src.fantasy vapid`; subject é `mailto:seu@email` |
| `FANTASY_AUTH_PER_MINUTE` | limite de tentativas de login/cadastro por IP por minuto (padrão 10) |
| `CORS_ORIGINS` | origens liberadas, separadas por vírgula (padrão `*`) |

Serviços que aceitam o Dockerfile direto: Render, Railway, Fly.io e Google Cloud Run.

- **Banco:** para várias instâncias use PostgreSQL. O SQLite serve para uma instância só, com volume persistente.
- **HTTPS:** é obrigatório para o app ser instalável no celular e para o service worker funcionar. Esses serviços já entregam HTTPS.

## App mobile

O app em `src/web/mobile` é um **PWA**: no celular, abra o endereço `/app`. No Android use "Instalar app" e no iPhone "Compartilhar → Adicionar à Tela de Início". Ele abre em tela cheia, tem ícone próprio e abre offline com os últimos dados.

Para publicar na **Play Store / App Store**, use o projeto Capacitor em `mobile-app/` (veja `mobile-app/README.md`):

```bash
cd mobile-app && npm install && npx cap add android
FANTASY_API=https://SEU-SERVIDOR npm run android   # abre o Android Studio para gerar o .aab
```

Para a Play Store, uma alternativa sem código nativo é um **TWA** (Trusted Web Activity) com o [Bubblewrap](https://github.com/GoogleChromeLabs/bubblewrap), apontando para o PWA já publicado.

## API

Todas as rotas ficam em `/api/fantasy`. A documentação interativa está em `/docs`.

| Método | Rota | |
|---|---|---|
| POST | `/register`, `/login`, `/logout` | conta (token Bearer) |
| PATCH | `/me` | e-mail e nome do time |
| POST | `/me/password` | trocar senha |
| POST | `/password/forgot`, `/password/reset` | recuperar senha por e-mail |
| GET | `/push/key` | chave pública VAPID |
| POST/DELETE | `/push/subscribe` | ativar/desativar notificações |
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

- Após 5 senhas erradas a conta fica bloqueada por 15 minutos; login, cadastro e recuperação têm limite por IP.
- Link de redefinir senha vale 1 hora e uma vez só; trocar a senha encerra as outras sessões.
- Quando a rodada fecha, quem ativou notificações recebe um push (Web Push com VAPID).

## Antes de publicar

- **Times e jogadores** são fictícios (`src/storage/seed.py`), sem marcas da NBA.
- **Dinheiro real:** apostas e prêmios em dinheiro têm regras legais próprias. O jogo atual usa só moeda virtual.
