# Fila Zero: estrutura de pastas

Legenda:

- `[HOJE]` entra no protótipo. O código pára a 19 de Dezembro às 11:30.
- `[SE DER]` só depois de tudo o que é `[HOJE]` funcionar.
- `[PILOTO]` fica para depois do hackathon. Não criar agora.
- `(+)` ficheiro novo em relação à estrutura anterior.
- `(~)` ficheiro que já existia e muda.

## A inovação em uma frase

Enquanto o utente espera, o sistema vê o que dá tempo de adiantar, e o médico recebe-o já com o resultado.

Regra: sugere o teste se `minutos até à consulta >= duração do teste + margem`. Nunca se aplica a vermelho e laranja. O sistema só sugere; quem pede o teste é o enfermeiro.

## Estrutura

```text
fila-zero/
├── docker-compose.yml                    [HOJE]   PostgreSQL + API (1 processo) + frontend
├── .env.example                          [HOJE]
├── README.md                             [HOJE]   como correr e utilizadores de exemplo
│
├── backend/
│   ├── Dockerfile                        [HOJE]
│   ├── requirements.txt                  [HOJE]
│   ├── config/
│   │   ├── exames.json                   [HOJE]   (+) duração, margem e sintomas de cada exame
│   │   ├── sinais_perigo.json            [HOJE]   validar com profissional de saúde
│   │   ├── perguntas_pretriagem.json     [SE DER]
│   │   ├── motivos.json                  [SE DER]
│   │   └── perfis_unidade.yaml           [PILOTO] níveis 1, 2 e 3
│   ├── app/
│   │   ├── main.py                       [HOJE]
│   │   ├── config.py                     [HOJE]
│   │   ├── database.py                   [HOJE]
│   │   ├── models.py                     [HOJE]   (~) inclui a tabela exames e codigo_acesso em episodios
│   │   ├── schemas.py                    [HOJE]   (~) inclui a sugestão de exame
│   │   ├── seed.py                       [HOJE]   (~) Rosa, Ana, Maria, João, Teresa, Carlos, Luísa, Pedro e Josefa
│   │   ├── auth.py                       [SE DER]
│   │   ├── routers/
│   │   │   ├── episodios.py              [HOJE]   (~) guardar a triagem devolve posição, hora e sugestão
│   │   │   ├── exames.py                 [HOJE]   (+) pedir, autorizar e guardar o resultado
│   │   │   ├── fila.py                   [HOJE]   ver a fila e chamar o próximo
│   │   │   ├── ws.py                     [HOJE]   canais hospital e sala
│   │   │   ├── demo.py                   [HOJE]   repõe os dados do pitch
│   │   │   ├── profissionais.py         [SE DER] (+) cadastro de médicos pelo director
│   │   │   ├── chegadas.py               [SE DER]
│   │   │   ├── marcacoes.py              [SE DER]
│   │   │   ├── painel.py                 [SE DER] (~) tempo por etapa
│   │   │   ├── auth.py                   [SE DER]
│   │   │   ├── pre_triagem.py            [SE DER]
│   │   │   ├── simulador.py              [PILOTO] hoje a conversa corre no frontend
│   │   │   ├── avaliacoes.py             [PILOTO]
│   │   │   ├── whatsapp.py               [PILOTO]
│   │   │   └── ussd.py                   [PILOTO]
│   │   └── services/
│   │       ├── motor_fila.py             [HOJE]   já feito: ordena e prevê a hora
│   │       ├── adiantar.py               [HOJE]   (+) já feito: a regra "dá tempo"
│   │       ├── relogio.py                [HOJE]   fixa as 09:00 na demonstração
│   │       ├── tempo_real.py             [HOJE]   (~) envia também ResultadoPronto
│   │       ├── prioridade_grupo.py       [SE DER] já tratado em motor_fila.py (campo especial)
│   │       ├── vagas.py                  [SE DER]
│   │       ├── sinais_perigo.py          [SE DER]
│   │       ├── circuitos.py              [PILOTO] (~) só o circuito rápido é separado
│   │       ├── perfis.py                 [PILOTO]
│   │       ├── conversa.py               [PILOTO]
│   │       ├── canais/                   [PILOTO] whatsapp.py e ussd.py
│   │       ├── notificacoes.py           [PILOTO]
│   │       ├── mensagens.py              [PILOTO]
│   │       ├── previsao.py               [PILOTO] procura por hora e dia
│   │       ├── tarefas.py                [PILOTO] faltas aos 15 minutos
│   │       └── auditoria.py              [PILOTO]
│   └── tests/
│       ├── test_fila.py                  [HOJE]   já feito: fila e regra "dá tempo"
│       ├── test_exames.py                [HOJE]   (+) pedir, guardar e avisar o médico
│       ├── test_vagas_concorrencia.py    [SE DER]
│       ├── test_anonimato.py             [SE DER]
│       ├── test_circuitos.py             [PILOTO]
│       ├── test_conversa.py              [PILOTO]
│       ├── test_ussd.py                  [PILOTO]
│       └── test_tarefas.py               [PILOTO]
│
└── frontend/
    ├── Dockerfile                        [HOJE]
    ├── package.json                      [HOJE]
    ├── vite.config.ts                    [HOJE]   proxy para a API
    ├── index.html                        [HOJE]
    └── src/
        ├── main.tsx                      [HOJE]
        ├── App.tsx                       [HOJE]
        ├── index.css                     [HOJE]   paleta 9
        ├── types.ts                      [HOJE]   (~) inclui Exame e Sugestao
        ├── api/client.ts                 [HOJE]
        ├── hooks/
        │   ├── useFila.ts                [HOJE]
        │   └── usePerfilUnidade.ts       [PILOTO]
        ├── components/
        │   ├── CorPrioridade.tsx         [HOJE]
        │   ├── CartaoUtente.tsx          [HOJE]   (~) mostra o resultado do exame
        │   ├── SugestaoExame.tsx         [HOJE]   (+) "Dá tempo: resultado às 09:20, consulta às 09:36"
        │   ├── RotaProtegida.tsx         [SE DER]
        │   ├── AvisoPrivacidade.tsx      [PILOTO]
        │   └── FilaPorCircuito.tsx       [PILOTO]
        ├── simuladores/
        │   ├── conversa.ts               [HOJE]   já feito
        │   └── Simuladores.tsx           [HOJE]   já feito
        └── pages/
            ├── hospital/
            │   ├── Enfermeiro.tsx        [HOJE]   (~) usa SugestaoExame
            │   ├── Medico.tsx            [HOJE]   (~) recebe ResultadoPronto
            │   ├── Pedidos.tsx           [HOJE]   (+) autorizar ou recusar exames
            │   ├── Medicos.tsx           [SE DER] (+) cadastro de médicos
            │   ├── Direccao.tsx          [HOJE]   pode começar com dados fixos
            │   ├── Sala.tsx              [SE DER] (~) uma fila por prioridade, só senha e consultório
            │   ├── Balcao.tsx            [SE DER]
            │   ├── Login.tsx             [SE DER]
            │   └── Demo.tsx              [SE DER] botão de reiniciar
            └── utente/
                ├── MinhaSenha.tsx        [SE DER] (~) entra pelo codigo_acesso, não pela senha
                ├── Marcar.tsx            [PILOTO] hoje o simulador faz esta parte
                └── Avaliar.tsx           [PILOTO]
```

## As três correcções

1. **Inovação:** entram `exames.json`, `exames.py`, `adiantar.py`, `test_exames.py` e `SugestaoExame.tsx`.
2. **Uma fila, não três:** quem marcou e quem não marcou partilham a mesma fila, ordenada pela prioridade. Só o circuito rápido (resultados e receitas) é separado, e fica para o piloto.
3. **Acesso do utente:** cada episódio tem um `codigo_acesso` aleatório. O link usa esse código, porque a senha (A099) é fácil de adivinhar.

```python
import secrets
codigo_acesso = secrets.token_urlsafe(16)
```

## config/exames.json

Valores de exemplo, a validar com a unidade.

```json
{
  "malaria": { "nome": "Teste de malária", "duracao_min": 20, "margem_min": 5, "sintomas": ["febre"] }
}
```

## O percurso da Josefa no código

1. `Enfermeiro.tsx` envia a cor amarela e o sintoma febre.
2. `routers/episodios.py` guarda a triagem.
3. `motor_fila.py` ordena: 7.º lugar, 36 minutos, consulta às 09:36.
4. `adiantar.py` compara: 36 >= 20 + 5, portanto sugere o teste.
5. `SugestaoExame.tsx` mostra "Dá tempo: resultado às 09:20, consulta às 09:36".
6. `routers/exames.py` regista o pedido do enfermeiro, a decisão do médico e, só se for autorizado, o resultado.
7. `tempo_real.py` envia `ResultadoPronto`.
8. `Medico.tsx` mostra o resultado antes de a Josefa entrar.

## Rotas de hoje

| Método e rota | Função |
|---|---|
| `GET /unidades/{id}/fila` | Fila ordenada, com hora prevista |
| `POST /episodios/{id}/triagem` | Guarda a cor e devolve a sugestão |
| `POST /episodios/{id}/exames` | Pede o exame |
| `PATCH /exames/{id}` | Guarda o resultado |
| `POST /fila/chamar-proximo` | Chama o próximo |
| `WS /ws/fila/{unidade_id}` | FilaActualizada, UtenteChamado, AlertaUrgente, ResultadoPronto |
| `POST /demo/reiniciar` | Repõe os dados do pitch |
