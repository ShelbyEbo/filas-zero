"""Fase 12: adaptador USSD (corpo padrao sessionId, phoneNumber, text)."""

import pytest

from app.config import definicoes
from app.services import mensagens
from app.services.canais import ussd
from tests.test_fluxo import api_db, esconder_vagas_ja_existentes, unidade  # noqa: F401  (fixtures reutilizadas)


@pytest.fixture(autouse=True)
def _so_as_vagas_do_teste(request):
    """As vagas do seed (ou de uma demonstracao) nao entram nestes testes."""
    if "db" in request.fixturenames or "api_db" in request.fixturenames:
        esconder_vagas_ja_existentes(request.getfixturevalue("db"))

SESSAO = "ATUid_teste_0001"
TELEFONE = "+244923000999"


@pytest.fixture(autouse=True)
def _simulador(monkeypatch):
    monkeypatch.setattr(definicoes, "CANAL_MODO", "simulador")
    monkeypatch.setattr(definicoes, "USSD_SHARED_SECRET", "")
    mensagens.caixa_saida.clear()


class Telemovel:
    """Simula a operadora: o `text` e cumulativo, separado por '*'."""

    def __init__(self, api_db, sessao=SESSAO):
        self.api, self.sessao, self.teclas = api_db, sessao, []

    def premir(self, tecla=None, headers=None):
        if tecla is not None:
            self.teclas.append(tecla)
        r = self.api.post(
            "/ussd",
            data={
                "sessionId": self.sessao,
                "serviceCode": "*123#",
                "phoneNumber": TELEFONE,
                "text": "*".join(self.teclas),
            },
            headers=headers or {},
        )
        return r


def _valida(resposta) -> str:
    assert resposta.status_code == 200, resposta.text
    texto = resposta.text
    assert texto.startswith(("CON ", "END ")), texto
    assert len(texto) <= 160, (len(texto), texto)
    return texto


def test_entrada_actual_e_o_ultimo_segmento():
    assert ussd.entrada_actual("") is None
    assert ussd.entrada_actual("0*0*1") == "1"
    assert ussd.entrada_actual("1*Joao Ficticio") == "Joao Ficticio"


def test_primeiro_ecra_continua_e_cabe(api_db):
    texto = _valida(Telemovel(api_db).premir())
    assert texto.startswith("CON Tem algum destes sinais?")


def test_sinal_de_perigo_termina_com_end(api_db):
    tel = Telemovel(api_db)
    tel.premir()
    texto = _valida(tel.premir("1"))
    assert texto.startswith("END URGENCIA.")


def test_fluxo_completo_por_ussd_valida_prefixos_e_tamanho(api_db, unidade):
    tel = Telemovel(api_db)
    texto = _valida(tel.premir())
    while "Tem algum destes sinais?" in texto:
        texto = _valida(tel.premir("0"))
    for tecla in ("1", "1", "2", "1", "1", "Ana Ficticia"):
        assert texto.startswith("CON ")
        texto = _valida(tel.premir(tecla))
    assert texto.startswith("CON Confirma Ana Ficticia")
    texto = _valida(tel.premir("1"))
    assert texto.startswith("END Marcado ") and "Senha A001" in texto
    # Confirmacao por SMS (registada em modo simulador).
    assert [e.canal for e in mensagens.caixa_saida] == ["sms", "sms"]


def test_aceita_corpo_json(api_db):
    r = api_db.post("/ussd", json={"sessionId": "json-1", "phoneNumber": TELEFONE, "text": ""})
    assert _valida(r).startswith("CON ")


def test_sem_session_id_devolve_400(api_db):
    assert api_db.post("/ussd", data={"phoneNumber": TELEFONE, "text": ""}).status_code == 400


def test_segredo_partilhado_quando_configurado(api_db, monkeypatch):
    monkeypatch.setattr(definicoes, "USSD_SHARED_SECRET", "segredo-da-operadora")
    tel = Telemovel(api_db, sessao="com-segredo")
    assert tel.premir().status_code == 403
    assert _valida(tel.premir(headers={"X-USSD-Secret": "segredo-da-operadora"})).startswith("CON ")
