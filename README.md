# Fila Zero no Hospital

Sistema de filas por prioridade clínica para unidades de saúde de Angola (Expo Jovem 2026). Organiza a ida ao hospital: pré-triagem e marcação (WhatsApp, USSD, web), chegada, triagem por cores de Manchester, fila por prioridade com hora-limite, chamada em tempo real, avaliação anónima e painel para a direcção.

Protótipo: corre num portátil com Docker, usa **só dados fictícios** e funciona sem internet (com o PostgreSQL local).

> Este README cobre sobretudo o backend (`apps/backend`). Como o frontend (`apps/frontend`) fala com a API está em [`apps/frontend/API.md`](apps/frontend/API.md).

## Arrancar

### Com Docker (recomendado para a demonstração)

```bash
docker compose up --build
```

- API em http://localhost:8000 (documentação interactiva em http://localhost:8000/docs), frontend em http://localhost:5173.
- Sem `.env`, arranca em modo de demonstração: PostgreSQL local, `DEMO_MODE=true`, `CANAL_MODO=simulador` e chaves de desenvolvimento. No arranque cria as tabelas e semeia os dados fictícios.
- Para mudar alguma coisa: `cp .env.example .env` na raiz e edita (ver [Variáveis](#variáveis-do-env)).

### Sem Docker (desenvolvimento)

```bash
cd apps/backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env          # e preenche DATABASE_URL
.venv/bin/uvicorn app.main:app --reload --workers 1
```

Aqui a configuração vem de `apps/backend/.env`. Noutro terminal, o frontend:

```bash
cd apps/frontend
npm ci
npm run dev                   # http://localhost:5173; /api vai para http://localhost:8000
```

Entra-se no hospital em `/entrar` com um utilizador do seed (ex. `medico1`); o ecrã da sala está em `/sala` e a demonstração em `/demo`.

### Supabase em vez do PostgreSQL local

Usa o **pooler de sessão** (Supabase → Connect → Session pooler), porque a ligação directa `db.<ref>.supabase.co` é só IPv6:

```
DATABASE_URL=postgresql://postgres.<REF>:<PASSWORD>@aws-1-<REGIAO>.pooler.supabase.com:5432/postgres
```

A palavra-passe vai **sem** os parênteses retos do modelo `[YOUR-PASSWORD]`. A ligação desliga a negociação GSSAPI (`gssencmode=disable`), que com o pooler deixava a ligação pendurada.

Atenção: cada pedido à base de dados remota custa uma ida e volta pela internet. Numa rede lenta (~1 s por pedido) um cenário de demonstração demora 30 a 60 segundos e a suite de testes ~18 minutos. **Para a apresentação, usa o PostgreSQL local.**

## Utilizadores do seed

Todos com a palavra-passe **`demo1234`** (fictícia). Entram por `POST /login`.

| Utilizador | Papel | Unidade | Consultório |
|---|---|---|---|
| `medico1` | médico (clínica geral) | Centro de Saúde Maianga (Nível 2) | C1 |
| `medico2` | médico (pediatria) | Centro de Saúde Maianga | C2 |
| `medico3` | médico (clínica geral) | Centro de Saúde Maianga | C3 |
| `medico4` | médico (clínica geral) | Hospital Geral de Luanda (Nível 3) | C1 |
| `medico5` | médico (ginecologia) | Hospital Geral de Luanda | C2 |
| `medico6` | médico (clínica geral) | Hospital Geral de Luanda | C3 |
| `balcao1` | balcão | Centro de Saúde Maianga | |
| `enfermeiro1` | enfermeiro | Centro de Saúde Maianga | |
| `direccao1` | direcção | Centro de Saúde Maianga | |
| `farmacia1` | farmácia | Centro de Saúde Maianga | |

O seed cria ainda 3 unidades (Posto de Saúde Rangel, Nível 1; Maianga, Nível 2; Hospital Geral, Nível 3), 7 serviços, 30 utentes fictícios e as 40 vagas do dia na unidade de Nível 2 (10 por hora, 6 de marcação e 4 espontâneas). O seed pode correr várias vezes sem duplicar nada.

## Cenários de demonstração

Só com `DEMO_MODE=true`; fora disso as rotas `/demo` respondem 404. Os cenários correm na unidade de Nível 2 e publicam a fila em tempo real, por isso os ecrãs ligados mudam logo.

**Histórico.** O seed cria `SEED_HISTORICO_SEMANAS` (8) semanas de movimento fictício no Centro de Saúde Maianga, até ontem: cerca de 1400 episódios, com pico de manhã e menos gente ao fim de semana, já triados e atendidos. Serve a procura prevista e os gráficos de ontem da direcção. É determinístico (dá sempre os mesmos números), não toca no dia de hoje e reconhece-se pelo código de acesso começado por `h`. O reiniciar mantém-no; só se refaz quando muda o dia ou o número de semanas. Com `0` não se cria (e os testes usam `0`).

| Pedido | O que faz |
|---|---|
| `POST /demo/reiniciar` | Apaga o movimento da demonstração (episódios, triagens, auditoria, ...), regenera as vagas de hoje, reactiva a equipa, apaga os utentes criados na demonstração e repõe o relógio. O histórico fica |
| `POST /demo/cenario/nove_horas` | Os cinco utentes da secção 5.1 do guia, às 09:00 (Luanda). Devolve, lado a lado, a **ordem de chegada** (Maria, João, Pedro, Ana, Rosa) e a **ordem Fila Zero** (Rosa, Ana, Maria, João, Pedro) |
| `POST /demo/cenario/josefa` | Josefa com febre, 6 pessoas à frente e 2 médicos: 36 min de espera, e o «Dá Tempo» sugere o teste de malária (20 + 5 min) |
| `GET /demo/relogio` | Hora do sistema |
| `POST /demo/relogio/fixar` | `{"instante": "2026-12-18T09:00:00+01:00"}` |
| `POST /demo/relogio/avancar` | `{"minutos": 16}`: por exemplo, para ver uma falta aos 15 min |
| `POST /demo/relogio/repor` | Volta à hora real |

Cada cenário começa por reiniciar, por isso correr os cenários várias vezes dá sempre o mesmo resultado (só os códigos de acesso, aleatórios, mudam). Os códigos de acesso vêm no campo `acessos` da resposta, para abrir a página do utente.

## Variáveis do `.env`

| Variável | Para quê | Por defeito |
|---|---|---|
| `DATABASE_URL` | PostgreSQL (local ou Supabase) | Docker: `postgresql://fila:fila@db:5432/fila_zero` |
| `JWT_SECRET` | Assina os JWT do pessoal | chave de desenvolvimento |
| `JWT_EXPIRA_HORAS` | Validade do JWT | `8` |
| `ENCRYPTION_KEY` | Chave Fernet: cifra documento e telefone | chave de desenvolvimento |
| `HASH_KEY` | Chave HMAC-SHA256: hash de pesquisa (distinta da anterior) | chave de desenvolvimento |
| `DEMO_MODE` | Liga `/demo` e o seed no arranque | Docker: `true` |
| `SEED_HISTORICO_SEMANAS` | Semanas de histórico fictício que o seed cria (0 desliga) | `8` |
| `CANAL_MODO` | `simulador` (nada sai do servidor) ou `real` | `simulador` |
| `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_ID` | Envio pela Cloud API da Meta (modo real) | vazio |
| `WHATSAPP_VERIFY_TOKEN` | GET de verificação do webhook | vazio |
| `WHATSAPP_APP_SECRET` | Confere `X-Hub-Signature-256`; sem ele o webhook rejeita tudo | vazio |
| `USSD_SHARED_SECRET` | Se definido, o callback USSD exige o cabeçalho `X-USSD-Secret` | vazio |

Fora do protótipo, **todas as chaves têm de ser trocadas** (gerar a Fernet com `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`).

## Arquitectura

Python 3.12, **FastAPI**, Pydantic v2, SQLAlchemy 2.0, PostgreSQL 16, JWT, WebSocket nativo, pytest. Um monólito modular: um só processo uvicorn (1 worker) e uma só base de dados. Sem Alembic: `create_all` no arranque.

```
routers/   validam (schemas.py), chamam um serviço, fazem commit e só depois publicam em tempo real
services/  todas as regras (motor_fila, adiantar e prioridade_grupo são puros)
models.py  as 13 tabelas
```

- **13 tabelas**: `unidades`, `profissionais`, `servicos`, `vagas`, `utentes`, `episodios`, `triagens`, `exames`, `atendimentos`, `avaliacoes`, `auditoria`, `sessoes_canal`, `notificacoes`.
- **Dois circuitos**: `rapido` (resultados, receitas, vacinas, curativos: ordem de chegada, alvo de 15 min, sem triagem, sem vaga) e `normal` (marcados e sem marcação na mesma fila clínica).
- **Fila** (secção 5.1): vermelho, depois laranja (por hora de triagem), depois amarelo/verde/azul pela hora-limite (início da espera + alvo: 60, 120 e 240 min; −30 min para grupo prioritário, que nunca passa à frente de vermelho ou laranja).
- **Estimativa**: pessoas à frente × duração média ÷ médicos activos (a duração passa à média real ao fim de 10 atendimentos no dia).
- **Valores clínicos** em `apps/backend/config/` (tempos-alvo, sinais de perigo, perguntas, motivos, exames do «Dá Tempo»), todos **a validar com profissional de saúde**.
- JSON em `snake_case`; valores dos enums em minúsculas, definidos uma só vez em `app/enums.py`; nomes do domínio em português sem acentos. Datas guardadas em UTC; apresentação em Africa/Luanda (UTC+1). A hora lê-se sempre de `services/relogio.agora()`.

### API

| Rota | Papel | Função |
|---|---|---|
| `POST /login` | público | JWT de 8 h |
| `POST /pre-triagem` | público | `urgencia` ou `marcar`, mais `nivel_cuidado` |
| `GET /vagas?especialidade=&municipio=` | público | Vagas livres para marcar |
| `POST /marcacoes` | público | Reserva a vaga; devolve `senha` e `codigo_acesso` |
| `POST /marcacoes/{id}/cancelar`, `/remarcar` | público (com `codigo_acesso`) | Liberta ou troca a vaga |
| `POST /chegadas` | balcão | Por documento, senha ou registo manual; sem vaga entra como `excedente` |
| `POST /episodios/{id}/triagem` | enfermeiro | Prioridade e sinais vitais; devolve a sugestão do «Dá Tempo» |
| `POST /exames`, `POST /exames/{id}/resultado` | enfermeiro | Pede e regista o resultado |
| `GET /unidades/{id}/fila` | hospital | Fila ordenada por circuito |
| `POST /fila/chamar-proximo` | médico | Chama o próximo (204 se vazia) |
| `POST /episodios/{id}/iniciar` | médico | O utente entrou no consultório |
| `POST /episodios/{id}/concluir` | médico | Fecha com um motivo de `motivos.json` |
| `POST /episodios/{id}/desistir` | balcão, enfermeiro | Regista a desistência |
| `GET /episodios/acesso/{codigo_acesso}` | público | Estado, posição e hora estimada do utente |
| `POST /avaliacoes` | público | Avaliação anónima |
| `GET /painel/{unidade_id}?dia=` | direcção | Indicadores, sectores, alertas |
| `GET /painel/{unidade_id}/previsao?dia=` | direcção | Chegadas previstas por hora (média do mesmo dia nas últimas 8 semanas) |
| `GET /painel/municipios?dia=` | direcção | Maquete do painel do Ministério: totais por município, motivos com menos de 5 casos escondidos |
| `GET /unidades`, `GET /unidades/{id}` | público | Unidades, especialidades e consultórios |
| `GET /unidades/{id}/sala` | público | Ecrã da sala: só senha e consultório |
| `GET /unidades/{id}/dia` | hospital | Todos os episódios de hoje, com lugar, previsão, médico e último exame |
| `GET /episodios/{id}` | hospital | Ficha: triagem (com oxigénio e pulso) e exames |
| `POST /episodios/{id}/triagem/simular` | enfermeiro | O que a triagem daria, sem gravar |
| `POST /exames/{id}/decisao` | médico | Autoriza (`em_curso`) ou recusa (`recusado`) o exame pedido |
| `GET /exames/tipos`, `GET /unidades/{id}/exames` | público · hospital | Exames do «Dá Tempo» e pedidos de hoje |
| `GET /chegadas/procurar?q=`, `GET /unidades/{id}/proxima-senha` | balcão | Procurar por senha ou documento; próxima senha |
| `POST /episodios/acesso/{codigo}/desistir` | público (com o código) | O utente cancela (antes de chegar) ou desiste |
| `GET /unidades/{id}/profissionais`, `POST /profissionais/{id}/estado` | direcção | Equipa; activo ou não muda a previsão |
| `GET /config/consulta` | hospital | Motivos e destinos da consulta |
| `POST /episodios/{id}/prioridade` | médico | Muda a cor de quem já foi triado (auditado) |
| `POST /episodios/{id}/reavaliar`, `POST /episodios/acesso/{codigo}/pior` | direcção · utente | Aviso ao enfermeiro (`AlertaUrgente` com `motivo`) |
| `POST /episodios/{id}/utente` | balcão | Corrige os dados do utente e o grupo prioritário |
| `POST /profissionais` | direcção | Cadastra um médico; devolve o utilizador e a palavra-passe temporária |
| `POST /simulador/mensagem` | público (modo simulador) | Simuladores de WhatsApp e USSD |
| `POST /ussd` | operadora | Callback USSD (`CON`/`END`, ≤ 160 caracteres) |
| `GET/POST /webhooks/whatsapp` | Meta | Verificação e mensagens |
| `/demo/...` | só com `DEMO_MODE` | Ver [Cenários](#cenários-de-demonstração) |
| `GET /health` | público | Estado da API |

«Hospital» = balcão, enfermeiro, médico e direcção, sempre só da sua unidade.

### Tempo real (WebSocket)

| Canal | Quem | Recebe |
|---|---|---|
| `/ws/fila/{unidade_id}?token=<jwt>` | pessoal da unidade | Os quatro eventos, sem nomes |
| `/ws/sala/{unidade_id}` | ecrã da sala | Só `senha`, `consultorio` e `estado` |
| `/ws/utente/{codigo_acesso}` | o utente | Só o seu estado, posição e hora estimada |

Eventos: `FilaActualizada`, `UtenteChamado`, `AlertaUrgente` e `ResultadoPronto` (os dois últimos só no canal hospital). Envelope: `{"evento": "...", "dados": {...}, "em": "2026-12-18T09:00:00Z"}`. A ligação **não** envia o estado inicial: o cliente pede primeiro a fila (`GET`) e depois liga.

### Tarefas em segundo plano

A cada 30 s: um marcado que passa a tolerância da unidade (15 min) fica `faltou` e a vaga `libertada`; as sessões de conversa paradas há mais de 24 h apagam-se.

## Testes

```bash
cd apps/backend && .venv/bin/pytest
```

Os testes que precisam de base de dados usam o `DATABASE_URL` do `apps/backend/.env` e correm cada um numa transacção revertida no fim: não deixam dados. Sem `DATABASE_URL`, são ignorados e correm só os testes puros. Dois testes repetem por variável de ambiente, porque são lentos numa rede remota:

- `REPETICOES_CONCORRENCIA=20`: corridas de reserva da mesma vaga (o guia pede 20; por defeito 3);
- `REPETICOES_DEMO=3`: reiniciar e correr os cenários (o guia pede 3; por defeito 2).

## Privacidade e segurança (checklist da secção 8)

| Ponto | Como está |
|---|---|
| Documento e telefone cifrados, pesquisa só por hash | Fernet (`ENCRYPTION_KEY`) + HMAC-SHA256 (`HASH_KEY`). O telefone só se decifra no envio de uma notificação |
| Nada de nome, telefone ou documento em logs, auditoria ou na sala | A auditoria recusa (erro) chaves pessoais no detalhe; os erros de SQL escondem os valores; a imagem Docker corre sem access log (os caminhos levam o `codigo_acesso` e o JWT); a sala só recebe senha, consultório e estado |
| Sala só com senha e consultório | Testado em `test_tempo_real.py` |
| `avaliacoes` sem ligação ao episódio e sem hora exacta | Só unidade, semana, nota e comentário; a avaliação **não** se audita (a linha desfaria o anonimato) |
| JWT validado nas rotas e no WebSocket do hospital | `exigir_papel(...)` nas rotas; o WebSocket recusa (1008) token inválido, papel errado ou outra unidade |
| Rotas de demonstração desligadas fora de `DEMO_MODE` | 404; o simulador também só existe com `CANAL_MODO=simulador` |
| Dados do protótipo fictícios | Seed e cenários só com dados fictícios |

Riscos que ficam: o comentário livre da avaliação pode conter o que o utente escrever; durante uma conversa de WhatsApp/USSD o nome fica em `sessoes_canal.dados` até ao fim da conversa (no máximo 24 h).

## Desvios ao guia (a validar pela equipa)

- **`POST /episodios/{id}/iniciar`** (médico): rota nova. A máquina de estados tem `chamado → em_atendimento`, mas a secção 6 não tinha rota para ela; sem ela não se concluía um atendimento e o painel não separava a chamada do início da consulta. Por isso `atendimentos.inicio` passou a aceitar nulo (entre a chamada e o início).
- **`app/services/painel.py`**: ficheiro fora da árvore. As regras do painel não podiam viver no router (regra de ouro 4).
- **Avaliação não auditada**, de propósito (ver acima).
- **Circuito rápido não consome vaga** nem conta como excedente.
- **Vermelho e laranja**: um espontâneo triado com estas cores liberta a vaga que tinha ocupado.
- **Fila única por unidade** (secção 5.1): um pediatra chama o próximo da fila geral.
- **Consultório parado** = fila com gente e sem movimento há 30 min (valor nosso).
- **O médico também muda a prioridade** de quem já foi triado (`POST /episodios/{id}/prioridade`). A regra 8 fica: o sistema nunca a muda sozinho; é sempre uma pessoa, e a auditoria guarda a anterior e a nova.
- **`AlertaUrgente` com `motivo`** para os avisos ao enfermeiro (sinal de perigo no balcão, utente que piorou, reavaliação), em vez de um quinto evento; o aviso fica em `episodios.aviso` até à triagem seguinte.
- **Perfis por nível** (`config/perfis_unidade.yaml`, fase 13): o nível 1 (posto) não tem laboratório, por isso não pede exames nem tem «Dá Tempo»; os níveis 2 e 3 têm tudo. `unidades.modulos` sobrepõe o perfil (ex. `{"marcacao": false}` tira a unidade das vagas). Sem o ficheiro, vale o nível 2.
- **Painel por município** aberto à direcção, porque ainda não há papel do Ministério (é uma maquete).
- **Destino e notas da consulta** em `atendimentos` (`config/destinos.json`, a validar). As notas são dados clínicos: nunca vão para a auditoria.
- **Ligação ao frontend**: rotas de leitura em `routers/vistas.py` (e `services/vistas.py`), fora da árvore do guia. O médico autoriza ou recusa o exame (pedido pelo `ESTRUTURA.md`); a triagem guarda oxigénio e pulso; com temperatura ≥ 37,5 °C (`febre_a_partir_de_c`, a validar) a triagem conta o sintoma febre para o «Dá Tempo».

## Pontos em aberto

Do guia (para a equipa e um profissional de saúde): tempos-alvo e o alvo de 15 min do circuito rápido; sinais de perigo e perguntas da pré-triagem (a lista actual é uma proposta); idade de idoso e `crianca_colo`; redução de 30 min; quota 60/40; motivos do painel; formato do callback USSD de cada operadora.

Do backend: fornecedor de SMS (em modo real o SMS falha de forma explícita); aprovação na Meta dos modelos `fila_zero_confirmacao`, `fila_zero_documentos` e `fila_zero_atraso`; quando disparar o aviso de atraso (a função existe); a conversa marca sempre em clínica geral; o painel por município ainda não tem papel próprio.

Do frontend: o cadastro de médicos não guarda horário nem email e não envia convite (ver `apps/frontend/API.md`).
