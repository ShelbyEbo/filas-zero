"""Funcoes que o frontend pedia e nao tinham rota: prioridade no consultorio,
avisos ao enfermeiro (balcao, utente, direccao), corrigir dados, cadastrar
medicos, e destino e notas da consulta."""

from sqlalchemy import select

from app import crypto, models
from tests.test_fluxo import (  # noqa: F401  (fixtures)
    _chegar,
    _hora,
    _triar,
    api_db,
    equipa,
    unidade,
)


def _auditoria(db, accao):
    return db.scalars(select(models.Auditoria).where(models.Auditoria.accao == accao)).all()


def _dia(api_db, equipa, unidade, episodio_id):
    dia = api_db.get(f"/unidades/{unidade.id}/dia", headers=equipa.medico).json()
    return next(e for e in dia["episodios"] if e["id"] == episodio_id)


# --- Prioridade no consultorio ---------------------------------------------------------


def test_medico_muda_a_prioridade_e_fica_auditado(api_db, db, unidade, equipa):
    a = _chegar(api_db, equipa, "Ana Ficticia", "00700000LA001", hora=_hora(9, 0))
    b = _chegar(api_db, equipa, "Rui Ficticio", "00700000LA002")
    _triar(api_db, equipa, a["episodio_id"], "verde")
    _triar(api_db, equipa, b["episodio_id"], "amarelo")
    assert _dia(api_db, equipa, unidade, a["episodio_id"])["posicao"] == 2

    r = api_db.post(f"/episodios/{a['episodio_id']}/prioridade", json={"prioridade": "laranja"}, headers=equipa.medico)
    assert r.status_code == 200, r.text
    linha = _dia(api_db, equipa, unidade, a["episodio_id"])
    assert (linha["prioridade"], linha["posicao"]) == ("laranja", 1)
    detalhe = _auditoria(db, "mudar_prioridade")[-1].detalhe
    assert detalhe == {"prioridade_anterior": "verde", "prioridade_nova": "laranja"}

    # So o medico; e so de quem ja foi triado.
    assert api_db.post(f"/episodios/{a['episodio_id']}/prioridade", json={"prioridade": "azul"}, headers=equipa.balcao).status_code == 403
    c = _chegar(api_db, equipa, "Caio Ficticio", "00700000LA003")
    assert api_db.post(f"/episodios/{c['episodio_id']}/prioridade", json={"prioridade": "azul"}, headers=equipa.medico).status_code == 409


# --- Avisos ao enfermeiro ---------------------------------------------------------------


def test_sinal_de_perigo_no_balcao_avisa_o_enfermeiro(api_db, db, unidade, equipa):
    ep = _chegar(api_db, equipa, "Ana Ficticia", "00800000LA001", hora=_hora(9, 0), sinal_perigo=True)
    linha = _dia(api_db, equipa, unidade, ep["episodio_id"])
    assert linha["aviso"] == "sinal_perigo"
    assert _auditoria(db, "aviso_enfermeiro")[-1].detalhe == {"motivo": "sinal_perigo"}

    _triar(api_db, equipa, ep["episodio_id"], "laranja")  # a triagem responde ao aviso
    assert _dia(api_db, equipa, unidade, ep["episodio_id"])["aviso"] is None


def test_aviso_chega_ao_hospital_pelo_websocket(api_db, db, unidade, equipa):
    ep = _chegar(api_db, equipa, "Ana Ficticia", "00800000LA002", hora=_hora(9, 0))
    token = equipa.medico["Authorization"].split()[1]
    with api_db.websocket_connect(f"/ws/fila/{unidade.id}?token={token}") as ws:
        r = api_db.post(f"/episodios/acesso/{ep['codigo_acesso']}/pior")
        assert r.status_code == 200, r.text
        eventos = [ws.receive_json(), ws.receive_json()]
    alerta = next(e for e in eventos if e["evento"] == "AlertaUrgente")
    assert alerta["dados"] == {"episodio_id": ep["episodio_id"], "senha": ep["senha"], "prioridade": None, "motivo": "piorou"}


def test_utente_que_piorou_nao_repete_o_aviso(api_db, db, unidade, equipa):
    ep = _chegar(api_db, equipa, "Ana Ficticia", "00800000LA003", hora=_hora(9, 0))
    for _ in range(3):
        assert api_db.post(f"/episodios/acesso/{ep['codigo_acesso']}/pior").status_code == 200
    assert len([a for a in _auditoria(db, "aviso_enfermeiro") if a.entidade_id == ep["episodio_id"]]) == 1


def test_direccao_pede_reavaliacao(api_db, db, unidade, equipa):
    ep = _chegar(api_db, equipa, "Ana Ficticia", "00800000LA004", hora=_hora(9, 0))
    _triar(api_db, equipa, ep["episodio_id"], "azul")
    r = api_db.post(f"/episodios/{ep['episodio_id']}/reavaliar", headers=equipa.direccao)
    assert r.status_code == 200, r.text
    assert _dia(api_db, equipa, unidade, ep["episodio_id"])["aviso"] == "reavaliar"
    assert api_db.post(f"/episodios/{ep['episodio_id']}/reavaliar", headers=equipa.balcao).status_code == 403


# --- Corrigir os dados ------------------------------------------------------------------


def test_balcao_corrige_dados_sem_os_por_na_auditoria(api_db, db, unidade, equipa):
    ep = _chegar(api_db, equipa, "Ana Fictcia", "00900000LA001", hora=_hora(9, 0))
    r = api_db.post(
        f"/episodios/{ep['episodio_id']}/utente",
        json={
            "utente": {
                "nome": "Ana Ficticia",
                "data_nascimento": "1990-01-02",
                "telefone": "+244 923 111 222",
                "tipo_documento": "bi",
                "numero_documento": "00900000LA009",
            },
            "grupo_prioritario": "gravida",
        },
        headers=equipa.balcao,
    )
    assert r.status_code == 200, r.text
    assert r.json()["nome"] == "Ana Ficticia" and r.json()["data_nascimento"] == "1990-01-02"
    utente = db.get(models.Utente, db.get(models.Episodio, ep["episodio_id"]).utente_id)
    assert utente.numero_documento_hash == crypto.hash_pesquisa("00900000LA009")
    assert "923" not in (utente.telefone_cifrado or "")  # cifrado
    assert db.get(models.Episodio, ep["episodio_id"]).grupo_prioritario == "gravida"
    detalhe = _auditoria(db, "corrigir_utente")[-1].detalhe
    assert set(detalhe["campos"]) == {"nome", "data_nascimento", "telefone", "documento", "grupo_prioritario"}
    assert "Ficticia" not in str(detalhe)


def test_corrigir_para_documento_de_outro_utente_e_recusado(api_db, db, unidade, equipa):
    _chegar(api_db, equipa, "Rui Ficticio", "00900000LA002", hora=_hora(9, 0))
    ana = _chegar(api_db, equipa, "Ana Ficticia", "00900000LA003")
    r = api_db.post(
        f"/episodios/{ana['episodio_id']}/utente",
        json={"utente": {"nome": "Ana Ficticia", "tipo_documento": "bi", "numero_documento": "00900000LA002"}},
        headers=equipa.balcao,
    )
    assert r.status_code == 400


# --- Cadastrar medicos ------------------------------------------------------------------


def test_direccao_cadastra_medico_que_consegue_entrar(api_db, db, unidade, equipa):
    r = api_db.post(
        "/profissionais",
        json={"nome": "Dra. Nova Ficticia", "especialidade": "pediatria", "consultorio": "C7"},
        headers=equipa.direccao,
    )
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert corpo["profissional"]["unidade_id"] == unidade.id and corpo["profissional"]["activo"]
    assert corpo["utilizador"].startswith("medico")
    login = api_db.post("/login", json={"utilizador": corpo["utilizador"], "palavra_passe": corpo["palavra_passe_temporaria"]})
    assert login.status_code == 200, login.text
    medicos = api_db.get(f"/unidades/{unidade.id}/dia", headers=equipa.direccao).json()["medicos_activos"]
    assert medicos == 2  # o da equipa de teste e o novo
    assert api_db.post("/profissionais", json={"nome": "X", "especialidade": "x", "consultorio": "C8"}, headers=equipa.medico).status_code == 403


# --- Destino e notas da consulta ----------------------------------------------------------


def test_concluir_guarda_destino_e_notas(api_db, db, unidade, equipa):
    ep = _chegar(api_db, equipa, "Ana Ficticia", "01000000LA001", hora=_hora(9, 0))
    _triar(api_db, equipa, ep["episodio_id"], "verde")
    api_db.post("/fila/chamar-proximo", json={}, headers=equipa.medico)
    api_db.post(f"/episodios/{ep['episodio_id']}/iniciar", headers=equipa.medico)

    destinos = api_db.get("/config/consulta", headers=equipa.medico).json()["destinos"]
    assert {"codigo": "farmacia", "nome": "Farmacia (levantar medicacao)"} in destinos
    errado = api_db.post(f"/episodios/{ep['episodio_id']}/concluir", json={"motivo_confirmado": "consulta_geral", "destino": "lua"}, headers=equipa.medico)
    assert errado.status_code == 400

    r = api_db.post(
        f"/episodios/{ep['episodio_id']}/concluir",
        json={"motivo_confirmado": "consulta_geral", "destino": "farmacia", "notas": "  Paracetamol 3 dias.  "},
        headers=equipa.medico,
    )
    assert r.status_code == 200, r.text
    at = db.scalars(select(models.Atendimento).where(models.Atendimento.episodio_id == ep["episodio_id"])).one()
    assert (at.destino, at.notas) == ("farmacia", "Paracetamol 3 dias.")
    assert all("Paracetamol" not in str(a.detalhe) for a in db.scalars(select(models.Auditoria)))
