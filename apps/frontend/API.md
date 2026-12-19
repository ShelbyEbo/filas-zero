# Ligação entre o frontend e a API

As páginas usam os tipos de `src/types.ts` e chamam `api.*` de `src/api/client.ts`.
O `client.ts` fala com as rotas reais do backend (`apps/backend`) e traduz o vocabulário.

- Em desenvolvimento e no Docker, o Vite reencaminha `/api/*` para `API_URL` (por omissão `http://localhost:8000`) e tira o `/api`. O WebSocket passa pelo mesmo caminho.
- Horas em ISO 8601. A hora "agora" vem sempre da API (a demonstração fixa as 09:00 de Luanda).
- Autenticação: `POST /login` com `{utilizador, palavra_passe}` (ex. `medico1` / `demo1234`) devolve o token e o profissional. Pedidos com `Authorization: Bearer <token>`; o WebSocket do hospital leva `?token=`. Uma resposta 401 termina a sessão.
- Erros: `{"erro": "...", "mensagem": "..."}` (validação: `{"detail": [...]}`).
- Variáveis: `VITE_API_URL` (opcional, outra base), `VITE_UNIDADE_ID` (unidade do ecrã da sala; sem ela, a primeira de nível 2).

## Vocabulário: backend → ecrãs

| Backend | Ecrãs |
|---|---|
| episódio `em_atendimento`, `concluido` | `em_consulta`, `atendido` |
| exame `em_curso` (autorizado pelo médico) | `autorizado` |
| circuito rápido `presente` (sem triagem) | `triado`, sem cor |
| `hora_estimada` | `hora_prevista` |
| evento `{evento, dados, em}` | `{tipo, dados}` |

Os códigos dos sinais de perigo (`src/lib/vocabulario.ts`) são os de `apps/backend/config/sinais_perigo.json`.

## Rotas usadas

| Função em `api` | Rota | Papel |
|---|---|---|
| `entrar` | `POST /login` | público |
| `fila` | `GET /unidades/{id}/dia`: todos os episódios de hoje com lugar, previsão, médico e último exame | hospital |
| `chamarProximo(…, 'consulta')` | `POST /fila/chamar-proximo` (normal, depois rápido) | médico |
| `chamarProximo(…, 'triagem')` | escolhe o primeiro `presente` da fila (não grava) | enfermeiro |
| `sala` | `GET /unidades/{id}/sala` (só senha e consultório) + `WS /ws/sala/{id}` | público |
| `episodio` | `GET /episodios/{id}` | hospital |
| `actualizarEpisodio` | `POST /episodios/{id}/iniciar` · `POST /episodios/{id}/concluir` (motivo obrigatório) | médico |
| `triagem` · `simularTriagem` | `POST /episodios/{id}/triagem` · `…/triagem/simular` (não grava) | enfermeiro |
| `tiposExame` | `GET /exames/tipos` | público |
| `pedirExame` | `POST /exames` | enfermeiro |
| `decidirExame` | `POST /exames/{id}/decisao` `{autorizar}` | médico |
| `guardarResultado` | `POST /exames/{id}/resultado` | enfermeiro |
| `pedidosExame` | `GET /unidades/{id}/exames` | médico, enfermeiro, direcção |
| `procurarChegada` | `GET /chegadas/procurar?q=` (senha ou nº do documento) | balcão |
| `confirmarChegada` · `registar` | `POST /chegadas` (modo `senha` · `manual`) | balcão |
| `proximaSenha` | `GET /unidades/{id}/proxima-senha` | balcão |
| `painel` | `GET /painel/{id}?dia=` (ontem) + pedidos de exame | direcção |
| `profissionais` · `estadoProfissional` | `GET /unidades/{id}/profissionais` · `POST /profissionais/{id}/estado` `{activo}` | direcção |
| `configConsulta` | `GET /config/consulta` (motivos de `config/motivos.json`) | hospital |
| `unidades` · `unidade` | `GET /unidades` · `GET /unidades/{id}` | público |
| `vagas` · `marcar` | `GET /vagas?especialidade=` (agrupadas por hora) · `POST /marcacoes` | público |
| `estadoUtente` · `desistir` | `GET /episodios/acesso/{codigo}` · `POST /episodios/acesso/{codigo}/desistir` | público (com o código) |
| `avaliar` | `POST /avaliacoes` (os pontos a melhorar vão no comentário) | público (com o código) |
| `reiniciarDemo` | `POST /demo/reiniciar` | só com `DEMO_MODE` |
| WebSocket do hospital | `WS /ws/fila/{id}?token=` | hospital |

## Ainda sem rota (o ecrã mostra "ainda não está disponível")

- Mudar a prioridade no consultório (só o enfermeiro, na reavaliação).
- "Avisar a enfermeira" a partir da visão geral da direcção.
- "Sinto-me pior" na página do utente.
- Cadastrar médicos na direcção (os estados `noutro_servico` e `convite_enviado` contam como inactivo).
- Corrigir os dados de um registo no balcão.
- Notas e destino da consulta (não se guardam; o destino não aparece).
- O alerta de sinal de perigo indicado no balcão (o ecrã pede para chamar o enfermeiro).
