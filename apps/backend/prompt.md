# Fila Zero no Hospital: guia de construção do backend

Prompt-mestre e plano por fases, por ordem de prioridade. Só backend. Feito para evitar conflitos: cada decisão está fixada uma vez e cada fase só toca nos seus ficheiros.

## 0. Como usar

1. Cola a secção 1 (prompt-mestre) no início de cada sessão com o assistente de código e anexa as secções 2 a 6.
2. Pede uma fase de cada vez (secção 7), com o modelo de pedido que aparece no fim dessa secção.
3. Só avanças quando o `pytest` estiver verde e a fase cumprir o seu «pronto quando».
4. Em caso de conflito entre documentos, vale por esta ordem: este guia (secção 2), o documento «Dá Tempo», o system design, a documentação antiga.

## 1. Prompt-mestre

```
És um engenheiro sénior de backend. Constróis o backend do Fila Zero no Hospital, um sistema de filas por prioridade clínica para unidades de saúde de Angola (Expo Jovem 2026). O protótipo corre num portátil com Docker, usa só dados fictícios e tem de funcionar sem internet.

PROJECTO
O Fila Zero organiza a ida ao hospital: pré-triagem e marcação (WhatsApp, USSD, web), chegada, triagem por cores de Manchester, fila por prioridade com hora-limite, chamada em tempo real, avaliação anónima e painel para a direcção. É um monólito modular: um só backend e uma só base de dados.

STACK
Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, PostgreSQL 16, JWT, WebSocket nativo, pytest. Um só processo uvicorn (1 worker). Sem Alembic: create_all no arranque e seed.

ARQUITECTURA (cada camada só fala com a de baixo)

  Clientes: frontend React, simuladores, WhatsApp, USSD, ecrãs do hospital
      |  HTTPS e WebSocket
  routers/    recebem o pedido, validam com schemas.py, chamam um serviço e respondem
      |
  services/   todas as regras: motor da fila, vagas, adiantar, estados, conversa, notificações
      |
  models.py + database.py    SQLAlchemy sobre PostgreSQL (13 tabelas)

  Transversais: auth.py (JWT e papéis), crypto.py, relogio.py, enums.py, erros.py,
  services/auditoria.py e services/tempo_real.py

Dependências permitidas:
- routers → services → models. Os serviços nunca importam routers.
- motor_fila.py, adiantar.py e prioridade_grupo.py são puros: não importam models nem database.
- tempo_real.py é chamado pelos routers só depois do commit.
- Só services/episodios.py altera o estado de um episódio.

PASTAS DO PROJECTO (esta árvore é a única que existe)

fila-zero/
├── docker-compose.yml          PostgreSQL, API (1 worker) e frontend
├── .env.example
├── .gitignore
├── README.md
├── frontend/                   React + Vite. FORA DO ÂMBITO: não crias nem alteras nada aqui.
└── backend/
    ├── Dockerfile
    ├── requirements.txt
    ├── config/                 valores editáveis sem mexer em Python
    │   ├── perfis_unidade.yaml     níveis 1, 2 e 3 (opcional)
    │   ├── sinais_perigo.json
    │   ├── perguntas_pretriagem.json
    │   ├── motivos.json
    │   └── regras_clinicas.yaml    tempos-alvo, redução de grupo, idade de idoso, tolerância, exames
    ├── app/
    │   ├── __init__.py
    │   ├── main.py             cria a app, create_all, rotas e tarefas
    │   ├── config.py           lê o .env
    │   ├── database.py         ligação ao PostgreSQL
    │   ├── enums.py            todos os valores fixos, numa só fonte
    │   ├── erros.py            excepções de domínio e mapeamento para HTTP
    │   ├── deps.py             sessão da base de dados e exigir_papel
    │   ├── crypto.py           cifrar, decifrar e hash_pesquisa
    │   ├── models.py           as 13 tabelas
    │   ├── schemas.py          o que a API recebe e devolve
    │   ├── auth.py             JWT e palavras-passe
    │   ├── seed.py             dados fictícios
    │   ├── routers/            só recebem pedidos e respondem
    │   │   ├── __init__.py
    │   │   ├── auth.py             POST /login
    │   │   ├── pre_triagem.py      POST /pre-triagem
    │   │   ├── marcacoes.py        vagas, marcar, cancelar, remarcar
    │   │   ├── chegadas.py         POST /chegadas
    │   │   ├── episodios.py        triagem, concluir, desistir, acesso por código
    │   │   ├── exames.py           pedir e registar resultado
    │   │   ├── fila.py             ver fila, chamar próximo
    │   │   ├── avaliacoes.py       POST /avaliacoes
    │   │   ├── painel.py           GET /painel/{unidade_id}
    │   │   ├── ws.py               /ws/fila, /ws/sala e /ws/utente
    │   │   ├── simulador.py        simuladores do frontend
    │   │   ├── ussd.py             callback da operadora
    │   │   ├── whatsapp.py         webhook da Meta
    │   │   └── demo.py             reiniciar seed e cenários (só com DEMO_MODE)
    │   └── services/           as regras do sistema
    │       ├── __init__.py
    │       ├── relogio.py          agora(), fixar, avancar, repor
    │       ├── sinais_perigo.py
    │       ├── vagas.py            quota 60/40 e reserva com bloqueio
    │       ├── motor_fila.py       cor, hora-limite e estimativa (puro)
    │       ├── prioridade_grupo.py grávida, idoso, deficiência (puro)
    │       ├── adiantar.py         sugestão Dá Tempo (puro)
    │       ├── episodios.py        máquina de estados
    │       ├── auditoria.py
    │       ├── tempo_real.py       gestor de WebSocket e eventos
    │       ├── tarefas.py          faltas aos 15 min e limpeza de sessões
    │       ├── conversa.py         estado da conversa, independente do canal
    │       ├── notificacoes.py
    │       ├── mensagens.py        envio WhatsApp e SMS (simulador ou real)
    │       ├── perfis.py           opcional
    │       ├── previsao.py         opcional
    │       └── canais/
    │           ├── __init__.py
    │           ├── ussd.py         menus CON e END
    │           └── whatsapp.py     assinatura, botões e idempotência
    └── tests/
        ├── conftest.py
        ├── test_relogio.py, test_motor_fila.py, test_adiantar.py
        ├── test_vagas_concorrencia.py, test_estados.py, test_auth.py
        ├── test_fluxo.py, test_tempo_real.py, test_tarefas.py
        ├── test_anonimato.py, test_painel.py
        └── test_conversa.py, test_ussd.py, test_whatsapp.py

REGRAS DE OURO
1. Segue as secções 2 (decisões fixas), 4 (dados), 5 (regras) e 6 (contratos) do guia, anexas a este prompt, sem as alterar. Se algo faltar ou entrar em conflito, pára e pergunta; não inventes.
2. Não cries ficheiros nem pastas fora da árvore acima, e não mexas em ficheiros fora da fase pedida.
3. Nomes do domínio em português sem acentos (episodios, hora_chegada, vermelho). JSON em snake_case. Valores dos enums em minúsculas, definidos uma só vez em app/enums.py.
4. Routers só validam, chamam um serviço e respondem. Toda a regra vive em services/.
5. Serviços nunca fazem commit. O router faz commit e só depois publica eventos em tempo real.
6. Nunca uses datetime.now(). Usa services/relogio.agora(). Datas guardadas em UTC com fuso; apresentação em Africa/Luanda.
7. O motor da fila é uma função pura, sem base de dados, testável sozinha.
8. O sistema nunca diagnostica e nunca baixa uma prioridade sozinho. O enfermeiro decide. Vermelho e laranja nunca esperam por ninguém.
9. Privacidade: documento e telefone cifrados (Fernet) com hash HMAC para pesquisa; avaliações sem episodio_id; payload da sala só com senha e consultório; auditoria sem dados pessoais.
10. Todo o valor clínico (tempos-alvo, sinais de perigo, idade de idoso, grupos prioritários) vem de config/ e fica marcado «a validar com profissional de saúde».
11. Cada fase termina com testes a passar e a lista dos ficheiros criados ou alterados.
```

## 2. Decisões fixas (não renegociar)

| Tema | Decisão |
|---|---|
| Circuitos | Dois: `rapido` (resultados, receitas, vacinas, curativos: ordem de chegada, alvo de 15 min, sem triagem) e `normal` (marcados e sem marcação na mesma fila clínica). Substitui a ideia anterior de três circuitos. |
| Origem | `marcado` ou `espontaneo`. Serve à quota 60/40 e às estatísticas, não à ordem da fila. |
| Prioridades | `vermelho`, `laranja`, `amarelo`, `verde`, `azul`. |
| Laranja | Prioridade fixa, logo a seguir ao vermelho, por hora de triagem. Os 10 min são só alvo para o alerta e para o indicador «atendidos dentro do tempo-alvo». |
| Hora-limite | Início da espera + alvo: amarelo 60, verde 120, azul 240 min. Início da espera: marcado → a mais tardia entre `hora_marcada` e `hora_chegada`; espontâneo → `hora_chegada`. |
| Grupo prioritário | `gravida`, `idoso`, `deficiencia` (e `crianca_colo`, a validar). Subtrai 30 min à hora-limite e nunca passa à frente de vermelho ou laranja. Idade mínima de idoso em config (60, a validar). |
| Quota 60/40 | Por hora e por unidade, entre vagas `marcacao` e `espontanea`, lida de `unidades.quota_marcacao`. Emergências ficam fora da quota. |
| Sem marcação e sem vaga | Nunca se recusa ninguém: regista-se com `excedente = true` e entra na fila. |
| Tolerância | 15 min depois da hora marcada: o episódio passa a `faltou` e a vaga fica `libertada`, utilizável por qualquer tipo. |
| Estados | `marcado`, `presente`, `triado`, `chamado`, `em_atendimento`, `concluido`, `faltou`, `desistiu`, `cancelado`. |
| Identificação do utente | `senha` curta (ex. A023, aparece na sala) e `codigo_acesso` aleatório de 8 caracteres (nunca aparece na sala) que autentica a página do utente e o seu WebSocket. |
| Autenticação | JWT de 8 h para `balcao`, `enfermeiro`, `medico`, `direccao`, `farmacia`. Sala e utente não têm conta. |
| Tempo real | Quatro eventos: `FilaActualizada`, `UtenteChamado`, `AlertaUrgente`, `ResultadoPronto`. Três canais WebSocket (hospital, sala, utente). |
| Canais | Uma só lógica em `conversa.py`. USSD e WhatsApp são adaptadores finos e os simuladores do frontend chamam o mesmo serviço. |
| Perfis de unidade | Níveis 1, 2 e 3 em `config/perfis_unidade.yaml`. É cortável: no pior caso, fica fixo o Nível 2. |
| Avaliação anónima | `avaliacoes` sem `episodio_id` e sem hora exacta, só a semana. `episodios.avaliacao_pedida` impede avaliar duas vezes. |

## 3. Estrutura final de ficheiros

Acrescenta `enums.py`, `erros.py`, `deps.py`, `crypto.py` e `conftest.py` ao que já tinhas desenhado.

```
backend/
├── Dockerfile, requirements.txt
├── config/
│   ├── perfis_unidade.yaml
│   ├── sinais_perigo.json
│   ├── perguntas_pretriagem.json
│   ├── motivos.json
│   └── regras_clinicas.yaml        # tempos-alvo, reducao_grupo, idade_idoso, tolerancia, exames
├── app/
│   ├── main.py, config.py, database.py
│   ├── enums.py, erros.py, deps.py, crypto.py
│   ├── models.py, schemas.py, auth.py, seed.py
│   ├── routers/
│   │   ├── auth.py, pre_triagem.py, marcacoes.py, chegadas.py
│   │   ├── episodios.py, exames.py, fila.py
│   │   ├── avaliacoes.py, painel.py, ws.py
│   │   ├── whatsapp.py, ussd.py, simulador.py, demo.py
│   └── services/
│       ├── relogio.py, sinais_perigo.py, vagas.py
│       ├── motor_fila.py, prioridade_grupo.py, adiantar.py
│       ├── episodios.py            # máquina de estados
│       ├── auditoria.py, tempo_real.py, tarefas.py
│       ├── conversa.py, notificacoes.py, mensagens.py
│       ├── canais/whatsapp.py, canais/ussd.py
│       └── perfis.py, previsao.py  # opcionais
└── tests/
    ├── conftest.py
    ├── test_relogio.py, test_motor_fila.py, test_adiantar.py
    ├── test_vagas_concorrencia.py, test_estados.py, test_auth.py
    ├── test_fluxo.py, test_tempo_real.py, test_tarefas.py
    ├── test_anonimato.py, test_painel.py
    └── test_conversa.py, test_ussd.py, test_whatsapp.py
```

## 4. Modelo de dados (13 tabelas)

Todas as chaves são `id` inteiro. Datas em UTC com fuso.

| Tabela | Campos |
|---|---|
| `unidades` | nome, municipio, nivel (1 a 3), quota_marcacao (0.60), tolerancia_falta_min (15), modulos (JSON) |
| `profissionais` | unidade_id, nome, utilizador (único), palavra_passe_hash, papel, especialidade, consultorio, activo |
| `servicos` | unidade_id, especialidade, circuito, documentos_necessarios (JSON), duracao_media_min (12) |
| `vagas` | unidade_id, especialidade, inicio, tipo (`marcacao` ou `espontanea`), estado (`livre`, `reservada`, `ocupada`, `libertada`) |
| `utentes` | nome, data_nascimento, telefone_cifrado, telefone_hash, tipo_documento (`bi`, `cedula`, `nenhum`), numero_documento_cifrado, numero_documento_hash |
| `episodios` | utente_id, unidade_id, vaga_id (opcional), servico_id (opcional), senha, codigo_acesso (único), canal (`whatsapp`, `ussd`, `web`, `balcao`), circuito, origem, estado, grupo_prioritario (opcional), excedente, hora_marcada, hora_chegada, hora_chamada, criada_em, avaliacao_pedida |
| `triagens` | episodio_id (único), prioridade, temperatura, peso, sinais_perigo (JSON), enfermeiro_id, criada_em |
| `exames` | episodio_id, tipo, estado (`pedido`, `em_curso`, `pronto`), sugerido_pelo_sistema, pedido_por, pedido_em, resultado_em, resultado (texto curto) |
| `atendimentos` | episodio_id (único), medico_id, consultorio, inicio, fim, motivo_confirmado (código de `motivos.json`) |
| `avaliacoes` | unidade_id, semana (ex. 2026-W51), nota (1 a 5), comentario. Sem `episodio_id`. |
| `auditoria` | utilizador_id (opcional), papel, accao, entidade, entidade_id, detalhe (JSON sem dados pessoais), criada_em |
| `sessoes_canal` | canal, identificador (hash do telefone ou sessionId), estado, dados (JSON), actualizada_em. Único por (canal, identificador). |
| `notificacoes` | episodio_id, canal, tipo (`confirmacao`, `documentos`, `atraso`, `chamada`, `lembrete`), estado (`pendente`, `enviada`, `falhou`), criada_em, enviada_em |

Notas para não haver conflito:
- A subida de prioridade pelo enfermeiro actualiza `triagens.prioridade` e regista na `auditoria` o valor anterior e o novo.
- A idempotência do WhatsApp guarda os últimos 20 ids de mensagens em `sessoes_canal.dados`, sem tabela extra.
- A senha reinicia por dia e por unidade (letra do circuito mais número).

## 5. Regras executáveis

### 5.1 Motor da fila (função pura)

Ordem, por esta chave:

1. Vermelho: `(0, hora_triagem, id)`
2. Laranja: `(1, hora_triagem, id)`
3. Amarelo, verde e azul: `(2, hora_limite, inicio_espera, id)`

`hora_limite = inicio_espera + tempo_alvo − 30 min (se grupo prioritário)`. O circuito `rapido` tem fila própria, por `hora_chegada`.

Teste de referência, às 09:00:

| Utente | Cor | Início da espera | Hora-limite | Ordem |
|---|---|---|---|---|
| Rosa | vermelho | 08:59 | imediato | 1 |
| Ana | laranja | 08:58 | prioridade fixa | 2 |
| Maria | verde | 07:10 | 09:10 | 3 |
| João | amarelo | 08:20 | 09:20 | 4 |
| Pedro | azul | 08:30 | 12:30 | 5 |

### 5.2 Hora estimada

`pessoas à frente × duração média ÷ médicos activos`, arredondada para cima ao minuto. A duração vem de `servicos.duracao_media_min` até haver 10 atendimentos concluídos na unidade nesse dia, e depois passa à média real. Sem médicos activos devolve `null` (sem estimativa). Exemplo: 6 × 12 ÷ 2 = 36 min.

### 5.3 «Dá Tempo» (adiantar.py)

Sugere ao enfermeiro pedir o exame na triagem quando `tempo_espera >= duracao_teste + margem`, em que `tempo_espera = hora_estimada − agora`.

- Nunca sugere para vermelho ou laranja.
- Só para exames configurados em `regras_clinicas.yaml` (febre → teste de malária, 20 min, margem 5 min).
- Não sugere se já houver exame pedido para o episódio.
- É sempre uma sugestão: quem pede é o enfermeiro, e o pedido fica na auditoria.
- Caso de teste: Josefa, febre, 36 min de espera, teste 20+5: sugere. Com 24 min, não sugere.

### 5.4 Vagas

- Geração: por hora, N vagas, com `round(N × quota)` do tipo `marcacao` e o resto `espontanea` (10 vagas: 6 e 4).
- Reserva: `SELECT ... FOR UPDATE` na vaga dentro de uma transacção. Se já não estiver livre, devolve `409` com as três próximas vagas livres do mesmo tipo.
- Chegada sem marcação: tenta ocupar uma vaga `espontanea` da hora actual; se não houver, regista com `excedente = true`. Nunca recusa.
- Vermelho e laranja nunca consomem vaga.

### 5.5 Máquina de estados do episódio

| De | Para |
|---|---|
| marcado | presente, faltou, cancelado |
| presente | triado, desistiu (circuito `rapido`: também chamado) |
| triado | chamado, desistiu |
| chamado | em_atendimento, desistiu |
| em_atendimento | concluido |

O episódio espontâneo nasce em `presente`. Qualquer outra transição devolve `409`. Toda a transição escreve na `auditoria`. Só `services/episodios.py` altera o estado.

### 5.6 Pré-triagem

- Lê `sinais_perigo.json` e `perguntas_pretriagem.json`, a mesma lista para web, WhatsApp e USSD.
- Qualquer sinal de perigo devolve `resultado: urgencia` e interrompe o fluxo.
- Nunca devolve «fique em casa». Febre recomenda sempre teste de malária.
- Devolve também `nivel_cuidado` (`urgencia`, `hospital` ou `posto`) para encaminhar casos simples para a unidade de Nível 1.

### 5.7 Privacidade

- Duas chaves distintas: `ENCRYPTION_KEY` (Fernet) e `HASH_KEY` (HMAC-SHA256).
- Nenhum log nem `auditoria.detalhe` com nome, telefone ou documento.
- Painel: esconder totais abaixo de 5 casos por motivo e município.
- Avaliação: aceita `codigo_acesso` só para marcar `avaliacao_pedida`; nada do episódio vai para `avaliacoes`.

## 6. Contratos

### API REST

| Rota | Papel | Função |
|---|---|---|
| `POST /login` | público | Devolve JWT |
| `POST /pre-triagem` | público | Respostas → `urgencia` ou `marcar`, mais `nivel_cuidado` |
| `GET /vagas?especialidade=&municipio=` | público | Vagas livres |
| `POST /marcacoes` | público | Reserva a vaga, devolve `senha` e `codigo_acesso` |
| `POST /marcacoes/{id}/cancelar` e `/remarcar` | público (com `codigo_acesso`) | Liberta ou troca a vaga |
| `POST /chegadas` | balcao | Confirma por documento, senha ou registo manual; escolhe circuito e grupo |
| `POST /episodios/{id}/triagem` | enfermeiro | Sinais vitais e prioridade; devolve sugestão do «Dá Tempo» |
| `POST /exames` e `POST /exames/{id}/resultado` | enfermeiro | Pede e regista o resultado |
| `GET /unidades/{id}/fila` | hospital | Fila ordenada por circuito |
| `POST /fila/chamar-proximo` | medico | Chama o próximo, com consultório |
| `POST /episodios/{id}/concluir` | medico | Fecha o atendimento com o motivo |
| `POST /episodios/{id}/desistir` | balcao, enfermeiro | Regista a desistência |
| `GET /episodios/acesso/{codigo_acesso}` | público | Estado, posição e hora estimada do utente |
| `POST /avaliacoes` | público | Avaliação anónima |
| `GET /painel/{unidade_id}` | direccao | Indicadores, sectores, alertas |
| `POST /simulador/mensagem` | público (modo simulador) | Mesmo motor de conversa |
| `POST /ussd` e `GET/POST /webhooks/whatsapp` | operadora e Meta | Adaptadores |
| `POST /demo/reiniciar` e `/demo/cenario/{nome}` | só com `DEMO_MODE` | Repõe o seed e carrega cenários |
| `GET /health` | público | Estado da API |

### WebSocket

| Canal | Quem | Autenticação | Conteúdo |
|---|---|---|---|
| `/ws/fila/{unidade_id}?token=` | balcao, enfermeiro, medico, direccao | JWT validado na ligação | Todos os eventos da unidade |
| `/ws/sala/{unidade_id}` | ecrã da sala | nenhuma | Só `senha`, `consultorio` e `estado` |
| `/ws/utente/{codigo_acesso}` | utente | o próprio código | Só o seu estado, posição e hora estimada |

Envelope de todas as mensagens: `{ "evento": "FilaActualizada", "dados": { }, "em": "2026-12-18T09:00:00Z" }`. O `AlertaUrgente` e o `ResultadoPronto` vão só para o canal hospital.

## 7. Fases de construção, por ordem de prioridade

A ordem segue as dependências: cada fase só usa o que as anteriores já provaram. As fases 1 a 11 são o caminho crítico da demonstração. As fases 12 e 13 acrescentam canais e extras. A fase 14 fecha o projecto.

**Modelo de pedido para cada fase:** «Fase N do guia. Lê as secções 1 a 6. Cria apenas estes ficheiros: [lista]. Cumpre estas tarefas: [lista]. Escreve estes testes: [lista]. Não alteres outros ficheiros. Termina com o pytest verde e a lista dos ficheiros criados ou alterados.»

### Fase 1. Fundação

**Ficheiros:** `docker-compose.yml`, `Dockerfile`, `requirements.txt`, `.env.example`, `app/config.py`, `app/database.py`, `app/enums.py`, `app/erros.py`, `app/crypto.py`, `app/services/relogio.py`, `app/main.py`, `tests/conftest.py`, `tests/test_relogio.py`.

**Tarefas:**
- Dependências: fastapi, uvicorn, sqlalchemy 2, psycopg, pydantic-settings, pyjwt, bcrypt, cryptography, pyyaml, httpx, pytest, pytest-asyncio.
- Variáveis no `.env.example`: `DATABASE_URL`, `JWT_SECRET`, `ENCRYPTION_KEY`, `HASH_KEY`, `DEMO_MODE`, `CANAL_MODO`, `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_ID`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET`, `USSD_SHARED_SECRET`.
- `enums.py` com todos os valores da secção 2 e 4, e nenhum outro ficheiro redefine valores.
- `relogio.py`: `agora()`, `fixar(dt)`, `avancar(minutos)` e `repor()`. É o único sítio onde se lê a hora real.
- `crypto.py`: `cifrar`, `decifrar` (Fernet) e `hash_pesquisa` (HMAC-SHA256).
- `erros.py`: excepções de domínio (`ConflitoVaga`, `TransicaoInvalida`, `NaoEncontrado`) e o mapeamento para HTTP.
- `main.py`: `create_all` no arranque, `GET /health`, uvicorn com 1 worker.
- `conftest.py`: base de dados PostgreSQL de teste (não SQLite, por causa dos bloqueios de linha) e relógio fixo por defeito.

**Pronto quando:** `docker compose up` levanta API e PostgreSQL, `GET /health` responde 200 e o teste do relógio passa.

### Fase 2. Modelos e dados de base

**Ficheiros:** `app/models.py`, `app/seed.py`, `config/regras_clinicas.yaml`, `config/motivos.json`.

**Tarefas:**
- As 13 tabelas da secção 4, com chaves estrangeiras, índices (`senha`, `codigo_acesso`, `numero_documento_hash`, `telefone_hash`, `estado`) e restrições de unicidade.
- `regras_clinicas.yaml`: tempos-alvo (laranja 10, amarelo 60, verde 120, azul 240, rápido 15), redução do grupo prioritário (30), idade de idoso (60), tolerância (15), exames (malária: 20 min, margem 5). Tudo marcado «a validar».
- `seed.py`, só dados fictícios: 3 unidades (níveis 1, 2 e 3), 6 médicos, um utilizador por papel (palavras-passe fictícias no README), 30 utentes e as vagas do dia.
- `seed.py` tem de poder ser repetido sem duplicar nada.

**Pronto quando:** `create_all` e `seed` correm duas vezes seguidas sem erro e o número de linhas por tabela é o esperado.

### Fase 3. Motor da fila (o coração do projecto)

**Ficheiros:** `app/services/motor_fila.py`, `app/services/prioridade_grupo.py`, `tests/test_motor_fila.py`.

**Tarefas:**
- Funções puras sobre uma dataclass `ItemFila`, sem base de dados: `tempo_alvo`, `inicio_espera`, `hora_limite`, `ordenar`, `estimar_hora`.
- `prioridade_grupo.py` decide o grupo (idade vs `idade_idoso`, grávida, deficiência) e devolve a redução em minutos.
- A ordem e a chave são exactamente as da secção 5.1.

**Testes:**
- O exemplo das 09:00 (Rosa, Ana, Maria, João, Pedro) com a ordem 1 a 5.
- Grupo prioritário: um idoso amarelo com limite 30 minutos mais cedo passa à frente de um verde.
- Um grupo prioritário nunca passa à frente de vermelho ou laranja.
- Empate de hora-limite desempata por início da espera e depois por id.
- Marcado que chega cedo conta desde a hora marcada; marcado atrasado conta desde a chegada.
- Estimativa: 6 × 12 ÷ 2 = 36; sem médicos devolve `None`.

**Pronto quando:** todos os testes passam sem tocar na base de dados.

### Fase 4. «Dá Tempo»

**Ficheiros:** `app/services/adiantar.py`, `tests/test_adiantar.py`.

**Tarefas:** implementar a regra da secção 5.3, lendo exames e margens de `regras_clinicas.yaml`.

**Testes:** o caso da Josefa (36 min, teste 20+5: sugere); 24 min não sugere; vermelho e laranja nunca sugerem; exame já pedido não volta a sugerir; sintoma sem exame configurado não sugere.

**Pronto quando:** a função é pura e os cinco testes passam.

### Fase 5. Vagas e concorrência

**Ficheiros:** `app/services/vagas.py`, `tests/test_vagas_concorrencia.py`.

**Tarefas:** gerar vagas 60/40, listar livres, reservar com bloqueio de linha, libertar e propor alternativas (secção 5.4).

**Testes:**
- 10 vagas por hora dão 6 `marcacao` e 4 `espontanea`.
- Duas reservas em simultâneo (duas threads, ligações diferentes) na mesma vaga: uma ganha e a outra recebe `ConflitoVaga` com alternativas.
- Vaga libertada fica utilizável por qualquer tipo.

**Pronto quando:** o teste de concorrência passa 20 vezes seguidas.

### Fase 6. Autenticação, papéis e auditoria

**Ficheiros:** `app/auth.py`, `app/deps.py`, `app/services/auditoria.py`, `app/routers/auth.py`, `tests/test_auth.py`.

**Tarefas:** login com bcrypt, JWT de 8 h, dependência `exigir_papel(...)`, e `auditar(...)` que recebe só identificadores, nunca dados pessoais.

**Testes:** papel errado devolve 403; token expirado devolve 401; a auditoria nunca guarda nome, telefone ou documento.

**Pronto quando:** cada papel só entra nas rotas que lhe cabem.

### Fase 7. Fluxo principal (a fatia vertical da demonstração)

Faz-se em quatro entregas, cada uma com os seus testes de fluxo em `tests/test_fluxo.py`.

**7a. Pré-triagem.** `config/sinais_perigo.json`, `config/perguntas_pretriagem.json`, `services/sinais_perigo.py`, `routers/pre_triagem.py`. Teste: convulsão devolve `urgencia`; febre nunca devolve «fique em casa».

**7b. Marcações.** `routers/marcacoes.py` (vagas, marcar, cancelar, remarcar), `services/episodios.py` (a máquina de estados da secção 5.5, em `tests/test_estados.py`). Teste: marcar devolve `senha` e `codigo_acesso`; remarcar liberta a vaga antiga.

**7c. Chegadas.** `routers/chegadas.py`: pesquisa por `numero_documento_hash`, por senha, ou registo manual ao balcão; circuito e grupo prioritário. Teste: chegada sem marcação e sem vaga entra com `excedente = true`.

**7d. Triagem, exames, fila e atendimento.** `routers/episodios.py`, `routers/exames.py`, `routers/fila.py`. A triagem devolve a sugestão do «Dá Tempo»; chamar o próximo regista `hora_chamada` e o consultório; concluir exige `motivo_confirmado` da lista; desistir está disponível.

**Pronto quando:** um teste de ponta a ponta percorre marcar, chegar, triar, chamar e concluir, e outro reproduz o cenário das 09:00 pela API.

### Fase 8. Tempo real

**Ficheiros:** `app/services/tempo_real.py`, `app/routers/ws.py`, `tests/test_tempo_real.py`.

**Tarefas:**
- Gestor de ligações em memória, por unidade e por canal.
- Os três canais e os quatro eventos da secção 6, com payloads separados: a sala só recebe `senha`, `consultorio` e `estado`.
- Os routers publicam só depois do commit. Uma triagem laranja dispara `FilaActualizada` e `AlertaUrgente`.
- Validar o JWT na ligação do canal hospital; recusar tokens inválidos.

**Testes:** o payload da sala nunca contém nome nem motivo; um utente só recebe o seu próprio estado; um cliente sem token não liga ao canal hospital.

**Pronto quando:** dois clientes WebSocket de teste vêem a fila mudar sem recarregar.

### Fase 9. Tarefas em segundo plano

**Ficheiros:** `app/services/tarefas.py`, `tests/test_tarefas.py`.

**Tarefas:** um ciclo asyncio de 30 segundos, iniciado no arranque, que marca `faltou` e liberta a vaga após a tolerância, e apaga sessões de canal antigas. Cada passo é uma função que os testes chamam directamente.

**Testes:** com o relógio fixo, 14 minutos não liberta e 16 minutos liberta; a vaga libertada volta a poder ser reservada.

**Pronto quando:** os testes passam e o ciclo não bloqueia o arranque.

### Fase 10. Avaliações e painel

**Ficheiros:** `app/routers/avaliacoes.py`, `app/routers/painel.py`, `tests/test_anonimato.py`, `tests/test_painel.py`.

**Tarefas:**
- Avaliação anónima, como na secção 5.7.
- Painel: espera média até à triagem e até ao médico, atendidos dentro do tempo-alvo por cor, faltas, desistências, satisfação, pico por hora e espera por sector (recepção, triagem, consultório) usando `hora_chegada`, `triagens.criada_em`, `hora_chamada` e `atendimentos.inicio`.
- Alerta de consultório parado ou com a maior espera.
- Totais por motivo e município escondidos abaixo de 5.

**Testes:** a tabela `avaliacoes` não tem coluna que a ligue ao episódio; o mesmo código não avalia duas vezes; o painel esconde totais pequenos.

**Pronto quando:** o painel devolve indicadores coerentes com os dados do seed.

### Fase 11. Demonstração

**Ficheiros:** `app/routers/demo.py`, extensão de `seed.py`.

**Tarefas:** protegido por `DEMO_MODE`. Reiniciar o seed num pedido; cenário `nove_horas` (os cinco utentes do exemplo); cenário `josefa` (febre, 36 min de espera); fixar e avançar o relógio; comparação «ordem de chegada» contra «Fila Zero» sobre os mesmos cinco utentes.

**Pronto quando:** reiniciar e correr os dois cenários três vezes seguidas dá sempre o mesmo resultado.

### Fase 12. Canais: conversa, USSD e WhatsApp

**Ficheiros:** `app/services/conversa.py`, `canais/ussd.py`, `canais/whatsapp.py`, `mensagens.py`, `notificacoes.py`, `routers/simulador.py`, `routers/ussd.py`, `routers/whatsapp.py`, e os testes `test_conversa.py`, `test_ussd.py`, `test_whatsapp.py`.

**Ordem interna (não a troques):**
1. `conversa.py`: máquina de estados independente do canal, com estado em `sessoes_canal`. Pré-triagem, escolha de unidade e hora, e marcação. O sinal de perigo termina a conversa.
2. `simulador.py`: liga os simuladores do frontend ao `conversa.py`.
3. USSD: resposta em texto a começar por `CON` ou `END`, com no máximo 160 caracteres por ecrã. Sinal de perigo termina com `END`. Teste com o corpo padrão `sessionId`, `phoneNumber`, `text`. O formato exacto do callback confirma-se com a operadora.
4. WhatsApp: GET de verificação, POST com assinatura `X-Hub-Signature-256`, idempotência pelos últimos ids, resposta `200` imediata e processamento em segundo plano.
5. `notificacoes.py` e `mensagens.py`: confirmação da marcação, documentos necessários e aviso de atraso. Com `CANAL_MODO=simulador` só registam. Fora da janela de 24 h do WhatsApp, só modelos aprovados.

**Pronto quando:** o fluxo completo corre pelo simulador, o teste USSD valida prefixos e tamanho, e o webhook rejeita assinaturas erradas.

### Fase 13. Opcionais (cortar primeiro)

- `services/perfis.py` e `perfis_unidade.yaml`: liga ou desliga módulos por nível da unidade.
- `services/previsao.py`: procura por hora e dia, pela média histórica.
- Painel por município para o Ministério (maquete).

### Fase 14. Fecho

- `README.md`: como arrancar, utilizadores de seed, cenários de demonstração, variáveis do `.env`.
- Revisão de privacidade: percorrer a lista da secção 8.
- `pytest` completo verde duas vezes seguidas, e `docker compose up` a partir de uma pasta limpa.
- Actualizar a documentação: stack FastAPI, 13 tabelas, dois circuitos, campos snake_case.

## 8. Cortes, verificação final e pontos em aberto

### Ordem de corte se faltar tempo

1. Fase 13 inteira.
2. USSD e WhatsApp reais (ficam os simuladores, passo 1 e 2 da fase 12).
3. `notificacoes.py` e `tarefas.py` limpeza de sessões.
4. Painel por sector e alertas (fica a espera média).
5. Avaliação anónima.

**Nunca cortar:** motor da fila, «Dá Tempo», concorrência das vagas, login por papéis, e o tempo real a reordenar a fila ao vivo.

### Checklist de privacidade e segurança

- Documento e telefone cifrados, e pesquisa só por hash.
- Nenhum nome, telefone ou documento em logs, auditoria ou eventos WebSocket da sala.
- Sala só com senha e consultório.
- `avaliacoes` sem ligação ao episódio e sem hora exacta.
- JWT validado nas rotas e no WebSocket do hospital.
- Rotas de demonstração desligadas fora de `DEMO_MODE`.
- Todos os dados do protótipo fictícios.

### Pontos em aberto para a equipa e para um profissional de saúde

- Tempos-alvo por cor e o alvo de 15 minutos do circuito rápido.
- Lista de sinais de perigo e as perguntas da pré-triagem.
- Idade de idoso, e se `crianca_colo` entra nos grupos prioritários.
- Redução de 30 minutos para grupos prioritários.
- Interpretação da quota 60/40 e o tratamento de quem chega sem vaga (aqui: nunca se recusa).
- Lista de motivos para o painel do Ministério.
- Formato exacto do callback USSD de cada operadora.