"""Leituras para o frontend (routers/vistas.py) e as accoes que o frontend precisa:
simular a triagem, decidir o exame, o utente desistir, a equipa activa."""

import json

from sqlalchemy import func, select

from app import auth, models
from tests.test_fluxo import (  # noqa: F401  (fixtures)
    _chegar,
    _hora,
    _marcar,
    _triar,
    _vagas_marcacao,
    api_db,
    equipa,
    unidade,
)


def _dia(api_db, equipa, unidade, papel="medico"):
    r = api_db.get(f"/unidades/{unidade.id}/dia", headers=getattr(equipa, papel))
    assert r.status_code == 200, r.text
    return r.json()


def _do_dia(dia, episodio_id):
    return next(e for e in dia["episodios"] if e["id"] == episodio_id)


def test_login_devolve_o_profissional(api_db, db, unidade):
    prof = models.Profissional(
        unidade_id=unidade.id, nome="Medica Ficticia", utilizador="vistas_login_1",
        palavra_passe_hash=auth.hash_palavra_passe("segredo-1"), papel="medico",
        consultorio="C9", activo=True,
    )
    db.add(prof)
    db.flush()
    r = api_db.post("/login", json={"utilizador": "vistas_login_1", "palavra_passe": "segredo-1"})
    assert r.status_code == 200, r.text
    p = r.json()["profissional"]
    assert p == {
        "id": prof.id, "nome": "Medica Ficticia", "papel": "medico", "unidade_id": unidade.id,
        "especialidade": None, "consultorio": "C9", "activo": True,
    }


def test_dia_mostra_fila_chamada_e_medico(api_db, db, unidade, equipa):
    a = _chegar(api_db, equipa, "Ana Ficticia", "00100000LA001", hora=_hora(9, 0))
    b = _chegar(api_db, equipa, "Rui Ficticio", "00100000LA002")
    _triar(api_db, equipa, a["episodio_id"], "verde")
    _triar(api_db, equipa, b["episodio_id"], "laranja")

    dia = _dia(api_db, equipa, unidade)
    assert dia["medicos_activos"] == 1
    rui = _do_dia(dia, b["episodio_id"])
    assert (rui["posicao"], rui["prioridade"], rui["nome"]) == (1, "laranja", "Rui Ficticio")
    assert _do_dia(dia, a["episodio_id"])["posicao"] == 2

    chamado = api_db.post("/fila/chamar-proximo", json={}, headers=equipa.medico).json()
    rui = _do_dia(_dia(api_db, equipa, unidade), chamado["episodio_id"])
    assert rui["estado"] == "chamado"
    assert (rui["consultorio"], rui["medico_nome"], rui["posicao"]) == ("C1", "Medico Ficticio", None)


def test_dia_e_so_da_propria_unidade(api_db, unidade, equipa):
    r = api_db.get(f"/unidades/{unidade.id + 999}/dia", headers=equipa.medico)
    assert r.status_code == 403
    assert api_db.get(f"/unidades/{unidade.id}/dia").status_code == 401


def test_simular_triagem_nao_grava_nada(api_db, db, unidade, equipa):
    ep = _chegar(api_db, equipa, "Josefa Ficticia", "00100000LA003", hora=_hora(9, 0))
    auditoria = db.scalar(select(func.count()).select_from(models.Auditoria))
    r = api_db.post(
        f"/episodios/{ep['episodio_id']}/triagem/simular",
        json={"prioridade": "amarelo", "temperatura": 38.4},
        headers=equipa.enfermeiro,
    )
    assert r.status_code == 200, r.text
    assert r.json()["posicao"] == 1 and r.json()["hora_limite"]

    episodio = db.get(models.Episodio, ep["episodio_id"])
    db.refresh(episodio)
    assert episodio.estado == "presente" and episodio.triagem is None
    assert db.scalar(select(func.count()).select_from(models.Auditoria)) == auditoria


def test_temperatura_de_febre_conta_como_sintoma(api_db, db, unidade, equipa):
    """Com 6 pessoas a frente ha tempo para o teste de malaria, mesmo sem marcar «febre»."""
    for i in range(6):
        e = _chegar(api_db, equipa, f"Utente {i}", f"0020000{i}LA00{i}", hora=_hora(9, 0))
        _triar(api_db, equipa, e["episodio_id"], "amarelo")  # chegaram antes: ficam a frente
    josefa = _chegar(api_db, equipa, "Josefa Ficticia", "00200009LA009")
    r = _triar(api_db, equipa, josefa["episodio_id"], "amarelo", temperatura=38.6, oxigenio=97, pulso=96)
    assert [s["exame"] for s in r["sugestoes"]] == ["malaria"]

    sem_febre = _chegar(api_db, equipa, "Pedro Ficticio", "00200010LA010")
    r = _triar(api_db, equipa, sem_febre["episodio_id"], "amarelo", temperatura=36.8)
    assert r["sugestoes"] == []

    ficha = api_db.get(f"/episodios/{josefa['episodio_id']}", headers=equipa.medico).json()
    assert (ficha["triagem"]["oxigenio"], ficha["triagem"]["pulso"]) == (97, 96)


def test_medico_autoriza_ou_recusa_o_exame(api_db, db, unidade, equipa):
    ep = _chegar(api_db, equipa, "Josefa Ficticia", "00300000LA001", hora=_hora(9, 0))
    _triar(api_db, equipa, ep["episodio_id"], "amarelo")
    pedido = api_db.post(
        "/exames", json={"episodio_id": ep["episodio_id"], "tipo": "malaria"}, headers=equipa.enfermeiro
    ).json()

    # So o medico decide.
    assert api_db.post(f"/exames/{pedido['id']}/decisao", json={"autorizar": True}, headers=equipa.enfermeiro).status_code == 403

    r = api_db.post(f"/exames/{pedido['id']}/decisao", json={"autorizar": True}, headers=equipa.medico)
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "em_curso" and r.json()["decidido_em"]
    assert api_db.post(f"/exames/{pedido['id']}/decisao", json={"autorizar": False}, headers=equipa.medico).status_code == 409

    linha = _do_dia(_dia(api_db, equipa, unidade), ep["episodio_id"])
    assert linha["exame"]["estado"] == "em_curso"
    assert linha["exame"]["nome"] == "Teste de malaria" and linha["exame"]["resultado_previsto"]

    pedidos = api_db.get(f"/unidades/{unidade.id}/exames", headers=equipa.medico).json()
    assert [(p["id"], p["senha"]) for p in pedidos] == [(pedido["id"], ep["senha"])]


def test_exame_recusado_nao_aceita_resultado(api_db, db, unidade, equipa):
    ep = _chegar(api_db, equipa, "Josefa Ficticia", "00300000LA002", hora=_hora(9, 0))
    _triar(api_db, equipa, ep["episodio_id"], "amarelo")
    pedido = api_db.post(
        "/exames", json={"episodio_id": ep["episodio_id"], "tipo": "malaria"}, headers=equipa.enfermeiro
    ).json()
    api_db.post(f"/exames/{pedido['id']}/decisao", json={"autorizar": False}, headers=equipa.medico)
    r = api_db.post(f"/exames/{pedido['id']}/resultado", json={"resultado": "negativo"}, headers=equipa.enfermeiro)
    assert r.status_code == 409


def test_sala_so_tem_senha_e_consultorio(api_db, db, unidade, equipa):
    a = _chegar(api_db, equipa, "Ana Ficticia", "00400000LA001", hora=_hora(9, 0))
    b = _chegar(api_db, equipa, "Rui Ficticio", "00400000LA002")
    _triar(api_db, equipa, a["episodio_id"], "verde")
    _triar(api_db, equipa, b["episodio_id"], "verde")
    api_db.post("/fila/chamar-proximo", json={}, headers=equipa.medico)

    r = api_db.get(f"/unidades/{unidade.id}/sala")  # publico
    assert r.status_code == 200, r.text
    sala = r.json()
    assert sala["actual"]["senha"] == a["senha"] and sala["actual"]["consultorio"] == "C1"
    assert sala["a_seguir"] == [b["senha"]]
    texto = json.dumps(sala)
    assert "Ficticia" not in texto and "Ficticio" not in texto


def test_utente_desiste_pela_sua_ligacao(api_db, db, unidade, equipa):
    vaga = _vagas_marcacao(db, unidade)[0]
    marcacao = _marcar(api_db, vaga.id).json()
    acesso = api_db.get(f"/episodios/acesso/{marcacao['codigo_acesso']}").json()
    assert acesso["unidade_id"] == unidade.id and acesso["unidade_nome"] == unidade.nome
    assert "nome" not in acesso

    r = api_db.post(f"/episodios/acesso/{marcacao['codigo_acesso']}/desistir")
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "cancelado"  # antes de chegar: cancela e liberta a vaga
    db.refresh(vaga)
    assert vaga.estado == "libertada"

    presente = _chegar(api_db, equipa, "Rui Ficticio", "00500000LA001", hora=_hora(9, 0))
    r = api_db.post(f"/episodios/acesso/{presente['codigo_acesso']}/desistir")
    assert r.json()["estado"] == "desistiu"
    assert api_db.post(f"/episodios/acesso/{presente['codigo_acesso']}/desistir").status_code == 409


def test_balcao_procura_pela_senha(api_db, db, unidade, equipa):
    ep = _chegar(api_db, equipa, "Ana Ficticia", "00600000LA001", hora=_hora(9, 0))
    r = api_db.get("/chegadas/procurar", params={"q": ep["senha"]}, headers=equipa.balcao)
    assert r.status_code == 200, r.text
    assert [e["id"] for e in r.json()] == [ep["episodio_id"]]
    r = api_db.get("/chegadas/procurar", params={"q": "00600000LA001"}, headers=equipa.balcao)
    assert [e["id"] for e in r.json()] == [ep["episodio_id"]]
    seguinte = api_db.get(f"/unidades/{unidade.id}/proxima-senha", headers=equipa.balcao).json()
    assert seguinte["senha"] != ep["senha"]


def test_direccao_poe_medico_em_pausa(api_db, db, unidade, equipa):
    medico = db.scalars(
        select(models.Profissional).where(
            models.Profissional.unidade_id == unidade.id, models.Profissional.papel == "medico"
        )
    ).one()
    r = api_db.post(f"/profissionais/{medico.id}/estado", json={"activo": False}, headers=equipa.direccao)
    assert r.status_code == 200, r.text
    assert r.json()["activo"] is False
    assert _dia(api_db, equipa, unidade, "direccao")["medicos_activos"] == 0
    assert api_db.post(f"/profissionais/{medico.id}/estado", json={"activo": True}, headers=equipa.medico).status_code == 403


def test_unidades_e_configuracao(api_db, db, unidade, equipa):
    u = api_db.get(f"/unidades/{unidade.id}").json()
    assert u["especialidades"] == ["clinica_geral"] and u["consultorios"] == ["C1"]
    assert u["urgencia_24h"] is False
    assert api_db.get("/exames/tipos").json() == [
        {"tipo": "malaria", "nome": "Teste de malaria", "duracao_min": 20, "margem_min": 5}
    ]
    motivos = api_db.get("/config/consulta", headers=equipa.medico).json()["motivos"]
    assert {"codigo": "febre_malaria", "nome": "Febre / suspeita de malaria"} in motivos
