"""Fase 8: WebSocket (hospital, sala, utente) e os quatro eventos (seccao 6).

Reaproveita a API de teste e as fixtures do fluxo (`api_db`, `unidade`,
`equipa`): tudo corre na sessao transaccional `db`, revertida no fim.

Para provar que um canal NAO recebeu um evento, faz-se a seguir outra accao
e confirma-se que a mensagem seguinte e a dessa accao (receive_json bloqueia).
"""

import json

import pytest
from starlette.websockets import WebSocketDisconnect

from app.services.tempo_real import gestor
from tests.test_fluxo import (  # noqa: F401  (fixtures reutilizadas)
    _chegar,
    _token,
    _triar,
    api_db,
    equipa,
    unidade,
)

CAMPOS_SALA = {"senha", "consultorio", "estado"}


@pytest.fixture(autouse=True)
def _gestor_limpo():
    gestor.limpar()
    yield
    gestor.limpar()


def _jwt(cabecalho: dict) -> str:
    return cabecalho["Authorization"].removeprefix("Bearer ")


def _hospital(api_db, unidade, cabecalho):
    return api_db.websocket_connect(f"/ws/fila/{unidade.id}?token={_jwt(cabecalho)}")


def _sala(api_db, unidade):
    return api_db.websocket_connect(f"/ws/sala/{unidade.id}")


def _chamar(api_db, equipa):
    r = api_db.post("/fila/chamar-proximo", json={}, headers=equipa.medico)
    assert r.status_code == 200, r.text
    return r.json()


def _sem_dados_pessoais(mensagem: dict, *proibidos: str) -> None:
    texto = json.dumps(mensagem).lower()
    for palavra in ("nome", "ficticia", "ficticio", "prioridade", "motivo", *proibidos):
        assert palavra not in texto, (palavra, mensagem)


# --- Canal hospital --------------------------------------------------------------------


def test_dois_clientes_do_hospital_veem_a_fila_mudar(api_db, unidade, equipa):
    with _hospital(api_db, unidade, equipa.medico) as a, _hospital(api_db, unidade, equipa.enfermeiro) as b:
        chegada = _chegar(api_db, equipa, "Ana Ficticia", "00100001LA001")
        for ws in (a, b):
            msg = ws.receive_json()
            assert msg["evento"] == "FilaActualizada"
            assert msg["em"] == "2026-12-18T09:00:00Z"
            assert [e["senha"] for e in msg["dados"]["triagem"]] == [chegada["senha"]]

        _triar(api_db, equipa, chegada["episodio_id"], "verde")
        for ws in (a, b):
            dados = ws.receive_json()["dados"]
            assert dados["triagem"] == []
            assert [(e["senha"], e["posicao"]) for e in dados["normal"]] == [(chegada["senha"], 1)]


def test_triagem_laranja_dispara_fila_e_alerta_so_no_hospital(api_db, unidade, equipa):
    ep = _chegar(api_db, equipa, "Bia Ficticia", "00100002LA002")
    with _hospital(api_db, unidade, equipa.enfermeiro) as hospital, _sala(api_db, unidade) as sala:
        _triar(api_db, equipa, ep["episodio_id"], "laranja")
        assert hospital.receive_json()["evento"] == "FilaActualizada"
        alerta = hospital.receive_json()
        assert alerta["evento"] == "AlertaUrgente"
        assert alerta["dados"] == {"episodio_id": ep["episodio_id"], "senha": ep["senha"], "prioridade": "laranja"}

        assert sala.receive_json()["evento"] == "FilaActualizada"
        _chegar(api_db, equipa, "Caio Ficticio", "00100003LA003")
        assert sala.receive_json()["evento"] == "FilaActualizada"  # nunca recebeu o alerta


def test_resultado_pronto_so_vai_para_o_hospital(api_db, unidade, equipa):
    ep = _chegar(api_db, equipa, "Dina Ficticia", "00100004LA004")
    _triar(api_db, equipa, ep["episodio_id"], "amarelo")
    exame = api_db.post(
        "/exames", json={"episodio_id": ep["episodio_id"], "tipo": "malaria"}, headers=equipa.enfermeiro
    ).json()
    with _hospital(api_db, unidade, equipa.enfermeiro) as hospital, _sala(api_db, unidade) as sala:
        api_db.post(f"/exames/{exame['id']}/resultado", json={"resultado": "positivo"}, headers=equipa.enfermeiro)
        msg = hospital.receive_json()
        assert msg["evento"] == "ResultadoPronto"
        assert msg["dados"]["exame_id"] == exame["id"]
        assert "positivo" not in json.dumps(msg)  # o resultado nao vai no evento

        _chegar(api_db, equipa, "Edu Ficticio", "00100005LA005")
        assert sala.receive_json()["evento"] == "FilaActualizada"


# --- Recusas --------------------------------------------------------------------------


def test_cliente_sem_token_nao_liga_ao_canal_hospital(api_db, unidade):
    with pytest.raises(WebSocketDisconnect) as exc:
        with api_db.websocket_connect(f"/ws/fila/{unidade.id}"):
            pass
    assert exc.value.code == 1008


@pytest.mark.parametrize(
    "token",
    [
        "isto.nao.e-um-jwt",
        "papel_farmacia",
        "outra_unidade",
    ],
)
def test_tokens_invalidos_sao_recusados(api_db, unidade, token):
    if token == "papel_farmacia":
        token = _jwt(_token("farmacia", unidade.id))
    elif token == "outra_unidade":
        token = _jwt(_token("medico", unidade.id + 10_000))
    with pytest.raises(WebSocketDisconnect):
        with api_db.websocket_connect(f"/ws/fila/{unidade.id}?token={token}"):
            pass


def test_codigo_de_utente_desconhecido_e_recusado(api_db):
    with pytest.raises(WebSocketDisconnect):
        with api_db.websocket_connect("/ws/utente/NAOEXIST"):
            pass


# --- Sala e utente ---------------------------------------------------------------------


def test_payload_da_sala_nunca_tem_nome_nem_motivo(api_db, unidade, equipa):
    with _sala(api_db, unidade) as sala:
        ep = _chegar(api_db, equipa, "Rosa Ficticia", "00100006LA006")
        _triar(api_db, equipa, ep["episodio_id"], "vermelho")
        _chamar(api_db, equipa)

        mensagens = [sala.receive_json() for _ in range(4)]
    assert [m["evento"] for m in mensagens] == [
        "FilaActualizada",  # chegada
        "FilaActualizada",  # triagem (o AlertaUrgente nao vem para a sala)
        "UtenteChamado",
        "FilaActualizada",  # depois da chamada
    ]
    for m in mensagens:
        _sem_dados_pessoais(m, "episodio_id")
        itens = m["dados"]["senhas"] if m["evento"] == "FilaActualizada" else [m["dados"]]
        assert all(set(i) == CAMPOS_SALA for i in itens), m
    assert mensagens[2]["dados"] == {"senha": ep["senha"], "consultorio": "C1", "estado": "chamado"}


def test_utente_so_recebe_o_seu_proprio_estado(api_db, unidade, equipa):
    a = _chegar(api_db, equipa, "Ana Ficticia", "00100007LA007")
    b = _chegar(api_db, equipa, "Bruno Ficticio", "00100008LA008")
    _triar(api_db, equipa, a["episodio_id"], "amarelo")
    _triar(api_db, equipa, b["episodio_id"], "verde")

    with api_db.websocket_connect(f"/ws/utente/{a['codigo_acesso']}") as wa, api_db.websocket_connect(
        f"/ws/utente/{b['codigo_acesso'].lower()}"
    ) as wb:
        _chamar(api_db, equipa)  # chama a Ana (amarelo antes de verde)

        chamada = wa.receive_json()
        assert chamada["evento"] == "UtenteChamado"
        assert chamada["dados"] == {"senha": a["senha"], "consultorio": "C1", "estado": "chamado"}
        estado_a = wa.receive_json()
        assert estado_a["dados"]["estado"] == "chamado" and estado_a["dados"]["posicao"] is None

        # O Bruno nao recebe a chamada da Ana: a primeira mensagem e a fila, so com ele.
        estado_b = wb.receive_json()
        assert estado_b["evento"] == "FilaActualizada"
        assert estado_b["dados"]["senha"] == b["senha"]
        assert estado_b["dados"]["posicao"] == 1
        assert a["senha"] not in json.dumps(estado_b)
        _sem_dados_pessoais(estado_b)
