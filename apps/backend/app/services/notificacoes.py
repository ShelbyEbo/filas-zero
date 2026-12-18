"""Notificacoes ao utente: confirmacao, documentos necessarios e atraso.

Em duas fases, por causa da regra de ouro 5 (servicos sem commit):
1. `preparar_*` cria linhas `pendente` em `notificacoes`, na transaccao de quem chama;
2. depois do commit, quem chama corre `enviar_pendentes`, que envia (ou so
   regista, em modo simulador) e marca `enviada` ou `falhou`; quem chama faz
   o segundo commit.

A tabela `notificacoes` nao guarda texto nem telefone: o telefone decifra-se
so no momento do envio. Episodios do canal web/balcao nao recebem nada (nao
ha telefone de conversa). USSD responde por SMS; WhatsApp por WhatsApp, e
fora da janela de 24 h so com modelos aprovados (nomes em MODELOS).
"""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import crypto, models
from app.enums import Canal, EstadoNotificacao, TipoNotificacao
from app.services import conversa, episodios, mensagens, relogio

log = logging.getLogger(__name__)

# Modelos a aprovar na Meta (nomes provisorios; parametros pela ordem).
MODELOS = {
    TipoNotificacao.confirmacao: "fila_zero_confirmacao",  # unidade, hora, senha
    TipoNotificacao.documentos: "fila_zero_documentos",  # lista de documentos
    TipoNotificacao.atraso: "fila_zero_atraso",  # senha, minutos
}

CANAIS_COM_TELEFONE = (Canal.whatsapp.value, Canal.ussd.value)


def _criar(db: Session, ep: models.Episodio, tipo: TipoNotificacao) -> models.Notificacao | None:
    if ep.canal not in CANAIS_COM_TELEFONE:
        return None
    n = models.Notificacao(
        episodio_id=ep.id, canal=ep.canal, tipo=tipo.value, estado=EstadoNotificacao.pendente.value
    )
    db.add(n)
    return n


def _documentos(db: Session, ep: models.Episodio) -> list[str]:
    servico = db.get(models.Servico, ep.servico_id) if ep.servico_id else None
    return list(servico.documentos_necessarios or []) if servico else []


def preparar_marcacao(db: Session, ep: models.Episodio) -> None:
    """Confirmacao da marcacao e, se o servico pedir, os documentos a levar."""
    _criar(db, ep, TipoNotificacao.confirmacao)
    if _documentos(db, ep):
        _criar(db, ep, TipoNotificacao.documentos)
    db.flush()


def preparar_atraso(db: Session, ep: models.Episodio) -> None:
    _criar(db, ep, TipoNotificacao.atraso)
    db.flush()


def _conteudo(db: Session, n: models.Notificacao, ep: models.Episodio) -> tuple[str, list[str]]:
    """(texto livre, parametros do modelo) para esta notificacao."""
    unidade = db.get(models.Unidade, ep.unidade_id)
    hora = ep.hora_marcada.astimezone(episodios.FUSO_LUANDA).strftime("%d/%m %H:%M") if ep.hora_marcada else ""
    tipo = TipoNotificacao(n.tipo)
    if tipo == TipoNotificacao.confirmacao:
        return (
            f"Fila Zero: marcacao em {unidade.nome}, {hora}. Senha {ep.senha}.",
            [unidade.nome, hora, ep.senha],
        )
    if tipo == TipoNotificacao.documentos:
        docs = ", ".join(_documentos(db, ep))
        return f"Fila Zero: leve {docs}.", [docs]
    if tipo == TipoNotificacao.atraso:
        return (
            f"Fila Zero: a senha {ep.senha} vai demorar mais do que o previsto. Pedimos desculpa.",
            [ep.senha],
        )
    return "", []  # pragma: no cover


def _enviar(db: Session, n: models.Notificacao) -> None:
    ep = db.get(models.Episodio, n.episodio_id)
    utente = db.get(models.Utente, ep.utente_id)
    if not utente.telefone_cifrado:
        raise mensagens.EnvioFalhou("utente sem telefone")
    telefone = crypto.decifrar(utente.telefone_cifrado)
    texto, parametros = _conteudo(db, n, ep)
    if n.canal == Canal.whatsapp.value:
        aberta = conversa.janela_whatsapp_aberta(db, crypto.hash_pesquisa(telefone))
        mensagens.enviar_whatsapp(
            telefone,
            texto=texto,
            modelo=None if aberta else MODELOS[TipoNotificacao(n.tipo)],
            parametros=parametros,
            janela_aberta=aberta,
        )
    else:
        mensagens.enviar_sms(telefone, texto)


def enviar_pendentes(db: Session, episodio_id: int | None = None) -> int:
    """Envia as pendentes (de um episodio, ou todas). Devolve quantas foram. Sem commit."""
    consulta = select(models.Notificacao).where(
        models.Notificacao.estado == EstadoNotificacao.pendente.value
    )
    if episodio_id is not None:
        consulta = consulta.where(models.Notificacao.episodio_id == episodio_id)
    enviadas = 0
    for n in db.execute(consulta.order_by(models.Notificacao.id)).scalars().all():
        try:
            _enviar(db, n)
            n.estado = EstadoNotificacao.enviada.value
            n.enviada_em = relogio.agora()
            enviadas += 1
        except mensagens.EnvioFalhou as exc:
            n.estado = EstadoNotificacao.falhou.value
            log.warning("notificacao %s falhou: %s", n.id, exc)
    db.flush()
    return enviadas
