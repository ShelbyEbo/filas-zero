"""Fase 6: login, JWT de 8 h, exigir_papel e auditoria sem dados pessoais.

- Os testes de token e de papeis sao puros (sem base de dados): usam uma app
  de teste com uma rota por papel, protegida por exigir_papel.
- Os testes de login e auditoria usam a sessao transaccional `db`.
"""

import uuid
from types import SimpleNamespace

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app import auth, models
from app.deps import exigir_papel, obter_db
from app.enums import Papel
from app.erros import NaoAutorizado, registar_handlers
from app.main import criar_app
from app.services import relogio
from app.services.auditoria import DadoPessoalNaAuditoria, auditar


def _token(papel: Papel, id: int = 1, unidade_id: int = 1) -> str:
    prof = SimpleNamespace(id=id, papel=papel.value, unidade_id=unidade_id)
    token, _ = auth.criar_token(prof)
    return token


def _cabecalho(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# --- JWT ----------------------------------------------------------------------


def test_token_ida_e_volta_so_com_identificadores():
    sessao = auth.ler_token(_token(Papel.enfermeiro, id=7, unidade_id=2))
    assert (sessao.utilizador_id, sessao.papel, sessao.unidade_id) == (7, Papel.enfermeiro, 2)


def test_token_valido_ate_as_8_horas_e_expira_depois():
    token = _token(Papel.medico)
    relogio.avancar(8 * 60 - 1)
    auth.ler_token(token)  # ainda valido
    relogio.avancar(2)
    with pytest.raises(NaoAutorizado):
        auth.ler_token(token)


def test_token_vale_com_o_relogio_da_demonstracao_a_frente_da_hora_real():
    """A demonstracao fixa 09:00 de Luanda; se ainda for madrugada, o token parece
    do futuro (iat). Tem de valer na mesma: so o relogio do sistema conta."""
    from datetime import datetime, timedelta, timezone

    relogio.fixar(datetime.now(timezone.utc) + timedelta(hours=6))
    sessao = auth.ler_token(_token(Papel.medico, id=3))
    assert sessao.utilizador_id == 3


def test_token_adulterado_e_recusado():
    token = _token(Papel.balcao)
    cabeca, carga, assinatura = token.split(".")
    with pytest.raises(NaoAutorizado):
        auth.ler_token(f"{cabeca}.{carga}.{assinatura[::-1]}")


# --- exigir_papel -------------------------------------------------------------


@pytest.fixture(scope="module")
def cliente_papeis() -> TestClient:
    """Uma rota por papel, cada uma so para esse papel."""
    app = FastAPI()
    registar_handlers(app)
    for papel in Papel:

        def rota(quem=Depends(exigir_papel(papel))):
            return {"papel": quem.papel.value}

        app.add_api_route(f"/so/{papel.value}", rota, methods=["GET"])
    return TestClient(app)


@pytest.mark.parametrize("papel", list(Papel))
def test_cada_papel_so_entra_na_sua_rota(cliente_papeis, papel):
    token = _token(papel)
    for rota in Papel:
        r = cliente_papeis.get(f"/so/{rota.value}", headers=_cabecalho(token))
        if rota == papel:
            assert r.status_code == 200, r.text
            assert r.json() == {"papel": papel.value}
        else:
            assert r.status_code == 403, (papel, rota, r.text)
            assert r.json()["erro"] == "papel_proibido"


def test_sem_token_devolve_401(cliente_papeis):
    r = cliente_papeis.get("/so/medico")
    assert r.status_code == 401
    assert r.json()["erro"] == "nao_autorizado"


def test_token_expirado_devolve_401(cliente_papeis):
    token = _token(Papel.medico)
    relogio.avancar(8 * 60 + 1)
    r = cliente_papeis.get("/so/medico", headers=_cabecalho(token))
    assert r.status_code == 401


def test_token_lixo_devolve_401(cliente_papeis):
    r = cliente_papeis.get("/so/medico", headers=_cabecalho("isto.nao.e-um-jwt"))
    assert r.status_code == 401


# --- POST /login (base de dados) ------------------------------------------------

PALAVRA_PASSE = "teste-1234"


@pytest.fixture()
def profissional(db) -> models.Profissional:
    u = models.Unidade(nome=f"Teste auth {uuid.uuid4().hex[:8]}", municipio="Teste", nivel=2)
    db.add(u)
    db.flush()
    p = models.Profissional(
        unidade_id=u.id,
        nome="Enfermeira Ficticia Teste",
        utilizador=f"enf_{uuid.uuid4().hex[:8]}",
        palavra_passe_hash=auth.hash_palavra_passe(PALAVRA_PASSE),
        papel=Papel.enfermeiro.value,
        activo=True,
    )
    db.add(p)
    db.flush()
    return p


@pytest.fixture()
def cliente(db) -> TestClient:
    app = criar_app()

    def _db_de_teste():
        yield db

    app.dependency_overrides[obter_db] = _db_de_teste
    return TestClient(app)  # sem `with`: nao corre o arranque (create_all/seed)


def test_login_devolve_jwt_de_8_horas(cliente, profissional):
    r = cliente.post(
        "/login", json={"utilizador": profissional.utilizador, "palavra_passe": PALAVRA_PASSE}
    )
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["token_type"] == "bearer"
    assert corpo["papel"] == "enfermeiro"
    sessao = auth.ler_token(corpo["access_token"])
    assert sessao.utilizador_id == profissional.id
    assert (sessao.expira_em - relogio.agora()).total_seconds() == 8 * 3600


@pytest.mark.parametrize(
    "utilizador, palavra_passe",
    [("certo", "errada"), ("nao_existe_xyz", PALAVRA_PASSE)],
)
def test_login_com_credenciais_erradas_devolve_401(cliente, profissional, utilizador, palavra_passe):
    nome = profissional.utilizador if utilizador == "certo" else utilizador
    r = cliente.post("/login", json={"utilizador": nome, "palavra_passe": palavra_passe})
    assert r.status_code == 401


def test_login_de_profissional_inactivo_devolve_401(cliente, profissional, db):
    profissional.activo = False
    db.flush()
    r = cliente.post(
        "/login", json={"utilizador": profissional.utilizador, "palavra_passe": PALAVRA_PASSE}
    )
    assert r.status_code == 401


# --- Auditoria ------------------------------------------------------------------


def test_login_fica_na_auditoria_sem_dados_pessoais(cliente, profissional, db):
    from sqlalchemy import select

    cliente.post(
        "/login", json={"utilizador": profissional.utilizador, "palavra_passe": PALAVRA_PASSE}
    )
    linha = db.execute(
        select(models.Auditoria).where(
            models.Auditoria.accao == "login",
            models.Auditoria.utilizador_id == profissional.id,
        )
    ).scalar_one()
    assert linha.entidade == "profissional" and linha.papel == "enfermeiro"
    gravado = repr([getattr(linha, c.name) for c in models.Auditoria.__table__.columns])
    assert profissional.nome not in gravado
    assert profissional.utilizador not in gravado


def test_tabela_auditoria_nao_tem_colunas_pessoais():
    colunas = {c.name for c in models.Auditoria.__table__.columns}
    assert colunas == {
        "id", "utilizador_id", "papel", "accao", "entidade", "entidade_id", "detalhe", "criada_em",
    }


@pytest.mark.parametrize(
    "detalhe",
    [
        {"nome": "Maria Ficticia"},
        {"telefone": "923000000"},
        {"numero_documento": "000000000LA000"},
        {"utente": {"data_nascimento": "1990-01-01"}},
        {"alteracoes": [{"telefone_novo": "923000001"}]},
        {"codigo_acesso": "ABCD1234"},
    ],
)
def test_auditoria_recusa_dados_pessoais(db, detalhe):
    with pytest.raises(DadoPessoalNaAuditoria):
        auditar(db, accao="teste", entidade="episodio", entidade_id=1, detalhe=detalhe)


def test_auditoria_aceita_identificadores_e_valores_simples(db):
    linha = auditar(
        db,
        accao="subir_prioridade",
        entidade="triagem",
        entidade_id=42,
        utilizador_id=7,
        papel=Papel.enfermeiro,
        detalhe={"prioridade_anterior": "amarelo", "prioridade_nova": "laranja"},
    )
    assert linha.id is not None
    assert linha.detalhe == {"prioridade_anterior": "amarelo", "prioridade_nova": "laranja"}
