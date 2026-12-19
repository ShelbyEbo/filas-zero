"""Episodios: triagem (e a sua simulacao), iniciar, concluir, desistir e o
acesso do utente por codigo (ver o estado e desistir).

Cada profissional so actua nos episodios da sua unidade (doutra unidade: 404).
"""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.auth import Sessao
from app.deps import exigir_papel, obter_db
from app.enums import PRIORIDADES_URGENTES, EstadoEpisodio, MotivoAviso, Papel, Prioridade
from app.erros import NaoEncontrado, TransicaoInvalida
from app.schemas import (
    ExameDoUtente,
    PedidoConcluir,
    PedidoPrioridade,
    PedidoTriagem,
    RespostaAcesso,
    RespostaEstado,
    RespostaTriagem,
    SugestaoExame,
)
from app.services import episodios, tempo_real, vistas

router = APIRouter(tags=["episodios"])


def _estado(ep: models.Episodio) -> RespostaEstado:
    return RespostaEstado(episodio_id=ep.id, senha=ep.senha, estado=ep.estado)


def _triar(db: Session, ep, pedido: PedidoTriagem, quem: Sessao) -> RespostaTriagem:
    triagem, sugestoes = episodios.triar(
        db, ep, enfermeiro_id=quem.utilizador_id, **pedido.model_dump()
    )
    lugar = episodios.lugar_de(episodios.fila_da_unidade(db, ep.unidade_id), ep.id)
    return RespostaTriagem(
        episodio_id=ep.id,
        estado=ep.estado,
        prioridade=triagem.prioridade,
        posicao=lugar.posicao if lugar else None,
        minutos_estimados=lugar.minutos_estimados if lugar else None,
        hora_estimada=lugar.hora_estimada if lugar else None,
        hora_limite=lugar.item.hora_limite if lugar else None,
        sugestoes=[SugestaoExame(**vars(s)) for s in sugestoes],
    )


@router.post("/episodios/{episodio_id}/triagem", response_model=RespostaTriagem)
def triar(
    episodio_id: int,
    pedido: PedidoTriagem,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.enfermeiro)),
) -> RespostaTriagem:
    ep = episodios.obter_da_unidade(db, episodio_id, quem.unidade_id)
    resposta = _triar(db, ep, pedido, quem)
    db.commit()
    tempo_real.fila_actualizada(db, ep.unidade_id)
    tempo_real.alerta_urgente(ep, resposta.prioridade)
    return resposta


@router.post("/episodios/{episodio_id}/triagem/simular", response_model=RespostaTriagem)
def simular_triagem(
    episodio_id: int,
    pedido: PedidoTriagem,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.enfermeiro)),
) -> RespostaTriagem:
    """O que a triagem daria (lugar, hora e «Da Tempo») sem gravar nada.

    Corre a triagem verdadeira num savepoint e desfa-o: a auditoria, a vaga e o
    estado ficam como estavam, e nao se publica nenhum evento.
    """
    ep = episodios.obter_da_unidade(db, episodio_id, quem.unidade_id)
    ensaio = db.begin_nested()
    try:
        return _triar(db, ep, pedido, quem)
    finally:
        ensaio.rollback()


@router.post("/episodios/{episodio_id}/iniciar", response_model=RespostaEstado)
def iniciar(
    episodio_id: int,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.medico)),
) -> RespostaEstado:
    ep = episodios.obter_da_unidade(db, episodio_id, quem.unidade_id)
    episodios.iniciar_atendimento(db, ep, medico_id=quem.utilizador_id)
    db.commit()
    tempo_real.fila_actualizada(db, ep.unidade_id)
    return _estado(ep)


@router.post("/episodios/{episodio_id}/concluir", response_model=RespostaEstado)
def concluir(
    episodio_id: int,
    pedido: PedidoConcluir,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.medico)),
) -> RespostaEstado:
    ep = episodios.obter_da_unidade(db, episodio_id, quem.unidade_id)
    episodios.concluir(
        db,
        ep,
        motivo_confirmado=pedido.motivo_confirmado,
        destino=pedido.destino,
        notas=pedido.notas,
        medico_id=quem.utilizador_id,
    )
    db.commit()
    tempo_real.fila_actualizada(db, ep.unidade_id)
    return _estado(ep)


@router.post("/episodios/{episodio_id}/prioridade", response_model=RespostaEstado)
def mudar_prioridade(
    episodio_id: int,
    pedido: PedidoPrioridade,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.medico)),
) -> RespostaEstado:
    """O medico muda a cor de um utente ja triado (auditado: anterior e nova)."""
    ep = episodios.obter_da_unidade(db, episodio_id, quem.unidade_id)
    anterior, nova = episodios.mudar_prioridade(
        db, ep, prioridade=pedido.prioridade, medico_id=quem.utilizador_id
    )
    db.commit()
    if nova != anterior:
        tempo_real.fila_actualizada(db, ep.unidade_id)
        if Prioridade(nova) in PRIORIDADES_URGENTES and ep.estado == EstadoEpisodio.triado.value:
            tempo_real.alerta_urgente(ep, nova)
    return _estado(ep)


@router.post("/episodios/{episodio_id}/reavaliar", response_model=RespostaEstado)
def pedir_reavaliacao(
    episodio_id: int,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.direccao)),
) -> RespostaEstado:
    """A direccao pede ao enfermeiro que reveja quem vai passar do limite."""
    ep = episodios.obter_da_unidade(db, episodio_id, quem.unidade_id)
    novo = episodios.avisar_enfermeiro(
        db, ep, motivo=MotivoAviso.reavaliar, utilizador_id=quem.utilizador_id, papel=quem.papel
    )
    db.commit()
    if novo:
        tempo_real.fila_actualizada(db, ep.unidade_id)
        tempo_real.aviso_enfermeiro(ep, MotivoAviso.reavaliar)
    return _estado(ep)


@router.post("/episodios/{episodio_id}/desistir", response_model=RespostaEstado)
def desistir(
    episodio_id: int,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.balcao, Papel.enfermeiro)),
) -> RespostaEstado:
    ep = episodios.obter_da_unidade(db, episodio_id, quem.unidade_id)
    episodios.desistir(db, ep, utilizador_id=quem.utilizador_id, papel=quem.papel)
    db.commit()
    tempo_real.fila_actualizada(db, ep.unidade_id)
    return _estado(ep)


def _por_codigo(db: Session, codigo_acesso: str) -> models.Episodio:
    ep = db.execute(
        select(models.Episodio).where(
            models.Episodio.codigo_acesso == codigo_acesso.strip().upper()
        )
    ).scalar_one_or_none()
    if ep is None:
        raise NaoEncontrado("codigo desconhecido")
    return ep


@router.get("/episodios/acesso/{codigo_acesso}", response_model=RespostaAcesso)
def acesso(codigo_acesso: str, db: Session = Depends(obter_db)) -> RespostaAcesso:
    ep = _por_codigo(db, codigo_acesso)
    lugar = episodios.lugar_de(episodios.fila_da_unidade(db, ep.unidade_id), ep.id)
    atendimento = db.execute(
        select(models.Atendimento).where(models.Atendimento.episodio_id == ep.id)
    ).scalar_one_or_none()
    return RespostaAcesso(
        senha=ep.senha,
        estado=ep.estado,
        circuito=ep.circuito,
        posicao=lugar.posicao if lugar else None,
        minutos_estimados=lugar.minutos_estimados if lugar else None,
        hora_estimada=lugar.hora_estimada if lugar else None,
        consultorio=atendimento.consultorio if atendimento else None,
        unidade_id=ep.unidade_id,
        unidade_nome=db.get(models.Unidade, ep.unidade_id).nome,
        hora_marcada=ep.hora_marcada,
        hora_chegada=ep.hora_chegada,
        hora_chamada=ep.hora_chamada,
        exame=_exame_do_utente(db, ep.id),
    )


def _exame_do_utente(db: Session, episodio_id: int) -> ExameDoUtente | None:
    ultimo = db.execute(
        select(models.Exame)
        .where(models.Exame.episodio_id == episodio_id)
        .order_by(models.Exame.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if ultimo is None:
        return None
    return ExameDoUtente(
        tipo=ultimo.tipo, nome=vistas.tipos_nome(ultimo.tipo), estado=ultimo.estado
    )


@router.post("/episodios/acesso/{codigo_acesso}/pior", response_model=RespostaEstado)
def utente_piorou(codigo_acesso: str, db: Session = Depends(obter_db)) -> RespostaEstado:
    """O utente diz que piorou: o enfermeiro recebe o aviso (so a senha, sem nome).
    Repetir dentro de 10 min nao volta a tocar no hospital."""
    ep = _por_codigo(db, codigo_acesso)
    novo = episodios.avisar_enfermeiro(db, ep, motivo=MotivoAviso.piorou)
    db.commit()
    if novo:
        tempo_real.fila_actualizada(db, ep.unidade_id)
        tempo_real.aviso_enfermeiro(ep, MotivoAviso.piorou)
    return _estado(ep)


@router.post("/episodios/acesso/{codigo_acesso}/desistir", response_model=RespostaEstado)
def desistir_pelo_utente(codigo_acesso: str, db: Session = Depends(obter_db)) -> RespostaEstado:
    """O proprio utente, pela sua ligacao: antes de chegar cancela (a vaga fica
    livre); ja na unidade, desiste. Depois do atendimento ja nao ha nada a fazer."""
    ep = _por_codigo(db, codigo_acesso)
    estado = EstadoEpisodio(ep.estado)
    if estado == EstadoEpisodio.marcado:
        episodios.cancelar(db, ep)
    elif estado in (EstadoEpisodio.presente, EstadoEpisodio.triado, EstadoEpisodio.chamado):
        episodios.desistir(db, ep, utilizador_id=None, papel=None)
    else:
        raise TransicaoInvalida("este episodio ja terminou", {"estado": ep.estado})
    db.commit()
    tempo_real.fila_actualizada(db, ep.unidade_id)
    return _estado(ep)
