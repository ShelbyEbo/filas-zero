"""Fase 12: webhook do WhatsApp (verificacao, assinatura, idempotencia, janela de 24 h)."""

import json
from datetime import timedelta

import pytest

from app import crypto, models
from app.config import definicoes
from app.services import conversa, mensagens, notificacoes, relogio
from app.services.canais import whatsapp
from tests.test_fluxo import api_db, unidade  # noqa: F401  (fixtures reutilizadas)

SEGREDO = "segredo-de-teste"
NUMERO = "244923111222"


@pytest.fixture(autouse=True)
def _configuracao(monkeypatch):
    monkeypatch.setattr(definicoes, "CANAL_MODO", "simulador")
    monkeypatch.setattr(definicoes, "WHATSAPP_APP_SECRET", SEGREDO)
    monkeypatch.setattr(definicoes, "WHATSAPP_VERIFY_TOKEN", "token-verificacao")
    mensagens.caixa_saida.clear()


def _payload(mensagem_id: str, texto: str = "ola", interactivo: str | None = None) -> dict:
    if interactivo is not None:
        msg = {"type": "interactive", "interactive": {"type": "button_reply", "button_reply": {"id": interactivo, "title": "x"}}}
    else:
        msg = {"type": "text", "text": {"body": texto}}
    return {
        "object": "whatsapp_business_account",
        "entry": [{"changes": [{"value": {"messages": [{"id": mensagem_id, "from": NUMERO, **msg}]}}]}],
    }


def _enviar(api_db, payload: dict, assinatura: str | None = "certa"):
    corpo = json.dumps(payload).encode()
    headers = {"Content-Type": "application/json"}
    if assinatura == "certa":
        headers["X-Hub-Signature-256"] = whatsapp.assinar(corpo, SEGREDO)
    elif assinatura is not None:
        headers["X-Hub-Signature-256"] = assinatura
    return api_db.post("/webhooks/whatsapp", content=corpo, headers=headers)


def _respostas():
    return [e for e in mensagens.caixa_saida if e.destino == NUMERO]


# --- Verificacao e assinatura ----------------------------------------------------------


def test_get_de_verificacao(api_db):
    certo = {"hub.mode": "subscribe", "hub.verify_token": "token-verificacao", "hub.challenge": "12345"}
    r = api_db.get("/webhooks/whatsapp", params=certo)
    assert (r.status_code, r.text) == (200, "12345")
    errado = {**certo, "hub.verify_token": "outro"}
    assert api_db.get("/webhooks/whatsapp", params=errado).status_code == 403


@pytest.mark.parametrize("assinatura", [None, "sha256=" + "0" * 64, "md5=abc"])
def test_webhook_rejeita_assinaturas_erradas(api_db, assinatura):
    assert _enviar(api_db, _payload("wamid.1"), assinatura).status_code == 403
    assert _respostas() == []


def test_sem_segredo_configurado_rejeita_sempre(api_db, monkeypatch):
    monkeypatch.setattr(definicoes, "WHATSAPP_APP_SECRET", "")
    assert _enviar(api_db, _payload("wamid.1")).status_code == 403


# --- Processamento -----------------------------------------------------------------------


def test_mensagem_valida_responde_200_e_responde_com_lista(api_db):
    r = _enviar(api_db, _payload("wamid.A"))
    assert r.status_code == 200
    assert r.json() == {"recebidas": 1}
    (resposta,) = _respostas()
    assert resposta.interactivo["type"] in ("button", "list")
    assert resposta.interactivo["body"]["text"] == "Tem algum destes sinais?"


def test_mesma_mensagem_repetida_nao_avanca_duas_vezes(api_db):
    _enviar(api_db, _payload("wamid.B"))
    _enviar(api_db, _payload("wamid.C", interactivo="1"))  # convulsoes: urgencia
    _enviar(api_db, _payload("wamid.C", interactivo="1"))  # a Meta repetiu o envio
    textos = [e.texto for e in _respostas()]
    assert len(textos) == 2
    assert textos[1].startswith("URGENCIA.")


def test_idempotencia_guarda_so_os_ultimos_20_ids(db):
    sessao = conversa.obter_sessao(db, "whatsapp", "teste-ids")
    for i in range(25):
        assert conversa.ja_processada(sessao, f"id{i}") is False
    assert sessao.dados["ultimos_ids"] == [f"id{i}" for i in range(5, 25)]
    assert conversa.ja_processada(sessao, "id24") is True


def test_botao_de_resposta_entra_como_tecla():
    (m,) = whatsapp.extrair_mensagens(_payload("wamid.D", interactivo="3"))
    assert (m.id, m.de, m.texto) == ("wamid.D", NUMERO, "3")


# --- Janela de 24 h ------------------------------------------------------------------


def test_fora_da_janela_so_vao_modelos_aprovados():
    with pytest.raises(mensagens.EnvioFalhou):
        mensagens.enviar_whatsapp(NUMERO, texto="ola", janela_aberta=False)
    mensagens.enviar_whatsapp(NUMERO, modelo="fila_zero_atraso", parametros=["A001"], janela_aberta=False)
    assert _respostas()[-1].modelo == "fila_zero_atraso"


def test_notificacao_de_atraso_usa_modelo_quando_a_janela_fechou(db, unidade):
    utente = models.Utente(
        nome="Utente Ficticio WA", telefone_cifrado=crypto.cifrar(NUMERO), telefone_hash=crypto.hash_pesquisa(NUMERO)
    )
    db.add(utente)
    db.flush()
    ep = models.Episodio(
        utente_id=utente.id, unidade_id=unidade.id, senha="A007", codigo_acesso="WAJANELA",
        canal="whatsapp", circuito="normal", origem="espontaneo", estado="triado",
    )
    db.add(ep)
    sessao = conversa.obter_sessao(db, "whatsapp", crypto.hash_pesquisa(NUMERO))
    conversa.registar_entrada(sessao)

    relogio.avancar(23 * 60)  # 23 h depois: janela aberta, texto livre
    notificacoes.preparar_atraso(db, ep)
    notificacoes.enviar_pendentes(db, ep.id)
    assert (_respostas()[-1].modelo, _respostas()[-1].texto.startswith("Fila Zero: a senha A007")) == (None, True)

    relogio.avancar(2 * 60)  # 25 h: so modelo aprovado
    notificacoes.preparar_atraso(db, ep)
    notificacoes.enviar_pendentes(db, ep.id)
    assert _respostas()[-1].modelo == "fila_zero_atraso"
    assert _respostas()[-1].parametros == ["A007"]
