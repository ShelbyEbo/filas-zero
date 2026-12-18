# Contrato entre o frontend e a API

O frontend não tem dados escritos no código: tudo vem destas rotas. Os tipos exactos
estão em `src/types.ts` e as chamadas em `src/api/client.ts`.

- Em desenvolvimento, o Vite reencaminha `/api/*` para `API_URL` (por omissão `http://localhost:8000`) e tira o `/api`. O WebSocket passa pelo mesmo caminho.
- Horas em ISO 8601 com fuso (`2026-12-18T09:36:00+01:00`). A hora "agora" vem sempre da API (`relogio.py` fixa as 09:00 na demonstração).
- Autenticação: `Authorization: Bearer <token>`. Uma resposta 401 termina a sessão.
- Erros: `{"detail": "mensagem para mostrar ao utilizador"}`.
- Variáveis: `VITE_API_URL` (opcional, outra base), `VITE_UNIDADE_ID` (unidade das páginas públicas, por omissão 1).

## Rotas de hoje (ESTRUTURA.md)

| Método e rota | Corpo | Resposta | Usada em |
|---|---|---|---|
| `GET /unidades/{id}/fila` | | `Fila`: unidade, agora, medicos_activos e **todos** os episódios do dia, com `posicao`, `hora_prevista`, `hora_limite`, `espera_min` e o último `exame` | todas as páginas do hospital |
| `POST /episodios/{id}/triagem` | `prioridade, sinais_perigo[], temperatura, oxigenio, pulso, peso` | `posicao, hora_prevista, hora_limite, sugestao` | Triagem |
| `POST /episodios/{id}/exames` | `tipo` | `Exame` (estado `pedido`, com `autorizar_ate`) | Triagem |
| `PATCH /exames/{id}` | `{estado: "autorizado" \| "recusado"}` ou `{resultado}` | `Exame` | Pedidos, Consulta, Fila do enfermeiro |
| `POST /fila/chamar-proximo` | `unidade_id, etapa: "triagem" \| "consulta"` | `EpisodioFila` ou `null` | Triagem, Consulta, Fila do médico |
| `WS /ws/fila/{unidade_id}` | | `{tipo, dados}`: `FilaActualizada`, `UtenteChamado`, `AlertaUrgente`, `ResultadoPronto` | hospital |
| `POST /demo/reiniciar` | | 204 | `/demo` |

## Rotas que as páginas também precisam

| Método e rota | Resposta | Usada em |
|---|---|---|
| `POST /episodios/{id}/triagem/simular` | igual à triagem, **sem gravar** (posição e "dá tempo" antes de guardar) | Triagem |
| `GET /episodios/{id}` | `EpisodioDetalhe`: triagem, exames, documento, acompanhante, telefone, data_nascimento | Consulta, Triagem (reavaliação), Novo registo (corrigir) |
| `PATCH /episodios/{id}` | `estado` (`em_consulta`, `atendido`…), `prioridade`, `notas`, `motivo_confirmado`, `destino` | Consulta, Fila do médico |
| `POST /episodios/{id}/reavaliar` | avisa a enfermeira (passou do limite) | Visão geral |
| `GET /exames/tipos` | `[{tipo, nome, duracao_min, margem_min}]` (config/exames.json) | Triagem |
| `GET /unidades/{id}/exames` | `PedidoExame[]` (exame + senha, nome, idade, prioridade, queixas, hora_prevista) | Pedidos |
| `GET /chegadas/procurar?unidade_id&q` | `EpisodioDetalhe[]` (por BI, cédula ou senha) | Chegadas |
| `POST /episodios/{id}/chegada` | `{especial}` → `EpisodioFila` (estado `presente`) | Chegadas |
| `GET /unidades/{id}/proxima-senha` | `{senha}` | Novo registo |
| `POST /chegadas` | registo sem marcação; com `episodio_id` corrige os dados | Novo registo |
| `POST /auth/login` | `{token, profissional}` | Login |
| `GET /unidades/{id}/painel` | `exames_por_autorizar, chegadas_ontem[{hora,total}], tempo_por_etapa[{etapa,minutos}]` | Visão geral, Ontem |
| `GET /unidades/{id}/profissionais` · `POST /profissionais` · `PATCH /profissionais/{id}` | profissionais; mudar `estado` recalcula a fila | Visão geral, Médicos |
| `GET /config/consulta` | `{motivos[], destinos[]}` | Consulta |
| `GET /unidades/{id}/sala` + `WS /ws/sala/{unidade_id}` | só senha e consultório: `actual, anteriores[], a_seguir[]` | Ecrã da sala, A minha senha |
| `GET /unidades?urgencia=true` · `GET /unidades` · `GET /unidades/{id}` | unidades (com `distancia_km`, `especialidades`, `consultorios`) | Urgência, Escolher a hora, Médicos |
| `GET /unidades/{id}/vagas?especialidade` | `{data, vagas[{id, inicio, livres, menos_gente}]}` | Escolher a hora |
| `POST /marcacoes` | `{codigo_acesso, senha, hora_marcada}`; vaga já ocupada → 409 | Escolher a hora |
| `GET /utente/{codigo_acesso}` | `EstadoUtente`: senha, posição, hora, exame e percurso, **nunca o nome** | A minha senha |
| `POST /utente/{codigo}/pior` · `POST /utente/{codigo}/desistir` | 204 | A minha senha |
| `POST /avaliacoes` | `{codigo_acesso, nota, melhorar[], comentario}`; guarda só unidade e semana | Avaliar |

Os identificadores dos sinais de perigo e dos sintomas estão em `src/lib/vocabulario.ts`
e têm de coincidir com `config/sinais_perigo.json`.
