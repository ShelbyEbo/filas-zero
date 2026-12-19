"""Episodios: maquina de estados (seccao 5.5) e marcacoes.

E o UNICO sitio que altera `episodios.estado` (regra do prompt-mestre).

    marcado        -> presente, faltou, cancelado
    presente       -> triado, desistiu   (circuito rapido: tambem chamado)
    triado         -> chamado, desistiu
    chamado        -> em_atendimento, desistiu
    em_atendimento -> concluido

O episodio marcado nasce em `marcado`; o espontaneo nasce em `presente`.
Qualquer outra transicao levanta TransicaoInvalida (409). Toda a transicao
escreve na auditoria (so identificadores).

Senha: letra do circuito + numero (A023). Reinicia por dia (de Luanda) e por
unidade, contada pelo dia da consulta. codigo_acesso: 8 caracteres
aleatorios, unico, nunca aparece na sala.

Os servicos nunca fazem commit (regra de ouro 5).
"""

from __future__ import annotations

import hmac
import json
import re
import secrets
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, selectinload

from app import crypto, models
from app.config import PASTA_CONFIG, regras_clinicas
from app.enums import (
    PRIORIDADES_URGENTES,
    Canal,
    Circuito,
    EstadoEpisodio,
    EstadoExame,
    GrupoPrioritario,
    MotivoAviso,
    Origem,
    Papel,
    Prioridade,
    TipoDocumento,
    TipoVaga,
)
from app.erros import NaoEncontrado, RegraNegocio, TransicaoInvalida
from app.services import adiantar, motor_fila, perfis, prioridade_grupo, relogio, vagas
from app.services.auditoria import auditar

E = EstadoEpisodio

TRANSICOES: dict[EstadoEpisodio, frozenset[EstadoEpisodio]] = {
    E.marcado: frozenset({E.presente, E.faltou, E.cancelado}),
    E.presente: frozenset({E.triado, E.desistiu}),
    E.triado: frozenset({E.chamado, E.desistiu}),
    E.chamado: frozenset({E.em_atendimento, E.desistiu}),
    E.em_atendimento: frozenset({E.concluido}),
}
# O circuito rapido nao tem triagem: de presente passa directamente a chamado.
TRANSICOES_RAPIDO_EXTRA: dict[EstadoEpisodio, frozenset[EstadoEpisodio]] = {
    E.presente: frozenset({E.chamado}),
}

LETRA_SENHA = {Circuito.normal: "A", Circuito.rapido: "R"}

# Angola nao tem hora de verao: Africa/Luanda e sempre UTC+1.
FUSO_LUANDA = timezone(timedelta(hours=1), "Africa/Luanda")

_ALFABETO_CODIGO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sem 0/O e 1/I
TAMANHO_CODIGO = 8


# --- Maquina de estados ---------------------------------------------------------


def transicoes_permitidas(estado: EstadoEpisodio | str, circuito: Circuito | str) -> frozenset:
    estado, circuito = E(estado), Circuito(circuito)
    permitidas = TRANSICOES.get(estado, frozenset())
    if circuito == Circuito.rapido:
        permitidas = permitidas | TRANSICOES_RAPIDO_EXTRA.get(estado, frozenset())
    return permitidas


def transitar(
    db: Session,
    episodio: models.Episodio,
    novo: EstadoEpisodio | str,
    *,
    utilizador_id: int | None = None,
    papel: Papel | str | None = None,
) -> models.Episodio:
    """Muda o estado se a transicao for permitida, e audita. Senao, 409."""
    actual, novo = E(episodio.estado), E(novo)
    if novo not in transicoes_permitidas(actual, episodio.circuito):
        raise TransicaoInvalida(
            f"transicao {actual.value} -> {novo.value} nao permitida",
            {"episodio_id": episodio.id, "de": actual.value, "para": novo.value},
        )
    episodio.estado = novo.value
    auditar(
        db,
        accao="transicao",
        entidade="episodio",
        entidade_id=episodio.id,
        utilizador_id=utilizador_id,
        papel=papel,
        detalhe={"de": actual.value, "para": novo.value},
    )
    db.flush()
    return episodio


# --- Identificacao: senha e codigo de acesso --------------------------------------


def _limites_dia_luanda(dia: date) -> tuple[datetime, datetime]:
    inicio = datetime.combine(dia, time(0, 0), tzinfo=FUSO_LUANDA).astimezone(timezone.utc)
    return inicio, inicio + timedelta(days=1)


limites_dia_luanda = _limites_dia_luanda  # publico, para o painel


def dia_luanda(instante: datetime) -> date:
    return instante.astimezone(FUSO_LUANDA).date()


def gerar_senha(
    db: Session,
    unidade_id: int,
    circuito: Circuito | str,
    quando: datetime,
    excluir_id: int | None = None,
) -> str:
    """Proxima senha do circuito na unidade, no dia (de Luanda) de `quando`."""
    letra = LETRA_SENHA[Circuito(circuito)]
    dia = dia_luanda(quando)
    # Bloqueio da transaccao: duas marcacoes em simultaneo nao recebem a mesma senha.
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:chave))"),
        {"chave": f"senha:{unidade_id}:{letra}:{dia.isoformat()}"},
    )
    inicio, fim = _limites_dia_luanda(dia)
    referencia = func.coalesce(models.Episodio.hora_marcada, models.Episodio.criada_em)
    consulta = (
        select(func.count())
        .select_from(models.Episodio)
        .where(
            models.Episodio.unidade_id == unidade_id,
            models.Episodio.senha.like(f"{letra}%"),
            referencia >= inicio,
            referencia < fim,
        )
    )
    if excluir_id is not None:
        consulta = consulta.where(models.Episodio.id != excluir_id)
    n = db.execute(consulta).scalar_one()
    return f"{letra}{n + 1:03d}"


def gerar_codigo_acesso(db: Session) -> str:
    """8 caracteres aleatorios (secrets), sem repetir um ja existente."""
    for _ in range(10):
        codigo = "".join(secrets.choice(_ALFABETO_CODIGO) for _ in range(TAMANHO_CODIGO))
        existe = db.execute(
            select(models.Episodio.id).where(models.Episodio.codigo_acesso == codigo)
        ).first()
        if existe is None:
            return codigo
    raise RuntimeError("nao foi possivel gerar um codigo de acesso unico")  # pragma: no cover


def obter_por_codigo(db: Session, episodio_id: int, codigo_acesso: str) -> models.Episodio:
    """Episodio pelo id, so se o codigo bater certo. Senao 404 (nao revela qual falhou)."""
    episodio = db.get(models.Episodio, episodio_id, with_for_update=True)
    if episodio is None or not hmac.compare_digest(
        episodio.codigo_acesso.encode(), codigo_acesso.strip().upper().encode()
    ):
        raise NaoEncontrado("marcacao nao encontrada")
    return episodio


# --- Utentes ----------------------------------------------------------------------


def normalizar_documento(numero: str) -> str:
    return re.sub(r"[\s\-.]", "", numero).upper()


def normalizar_telefone(numero: str) -> str:
    digitos = re.sub(r"\D", "", numero)
    if len(digitos) == 12 and digitos.startswith("244"):
        digitos = digitos[3:]
    return digitos


def obter_ou_criar_utente(
    db: Session,
    *,
    nome: str,
    data_nascimento: date | None = None,
    telefone: str | None = None,
    tipo_documento: TipoDocumento | str = TipoDocumento.nenhum,
    numero_documento: str | None = None,
) -> models.Utente:
    """Procura pelo hash do documento; se nao houver, cria (sempre cifrado).

    Nao junta utentes pelo telefone: um telefone e muitas vezes da familia toda.
    Um utente encontrado pelo documento nao tem os dados alterados aqui.
    """
    tipo_documento = TipoDocumento(tipo_documento)
    doc = normalizar_documento(numero_documento) if numero_documento else None
    if tipo_documento != TipoDocumento.nenhum and not doc:
        raise RegraNegocio("falta o numero do documento")
    if tipo_documento == TipoDocumento.nenhum:
        doc = None

    doc_hash = crypto.hash_pesquisa(doc) if doc else None
    if doc_hash:
        existente = db.execute(
            select(models.Utente).where(models.Utente.numero_documento_hash == doc_hash)
        ).scalar_one_or_none()
        if existente is not None:
            return existente

    tel = normalizar_telefone(telefone) if telefone else None
    utente = models.Utente(
        nome=nome.strip(),
        data_nascimento=data_nascimento,
        telefone_cifrado=crypto.cifrar(tel) if tel else None,
        telefone_hash=crypto.hash_pesquisa(tel) if tel else None,
        tipo_documento=tipo_documento.value,
        numero_documento_cifrado=crypto.cifrar(doc) if doc else None,
        numero_documento_hash=doc_hash,
    )
    db.add(utente)
    db.flush()
    return utente


# --- Marcacoes ----------------------------------------------------------------------


def _servico(db: Session, unidade_id: int, especialidade: str) -> models.Servico | None:
    return db.execute(
        select(models.Servico).where(
            models.Servico.unidade_id == unidade_id,
            models.Servico.especialidade == especialidade,
        )
    ).scalar_one_or_none()


def marcar(
    db: Session, *, vaga_id: int, utente: models.Utente, canal: Canal | str = Canal.web
) -> models.Episodio:
    """Reserva a vaga (bloqueio de linha) e cria o episodio em `marcado`."""
    vaga = vagas.reservar(db, vaga_id, TipoVaga.marcacao)  # ConflitoVaga (409) se ocupada
    if vaga.inicio < relogio.agora():
        raise RegraNegocio("a vaga ja passou", {"vaga_id": vaga.id})

    servico = _servico(db, vaga.unidade_id, vaga.especialidade)
    circuito = Circuito(servico.circuito) if servico else Circuito.normal
    episodio = models.Episodio(
        utente_id=utente.id,
        unidade_id=vaga.unidade_id,
        vaga_id=vaga.id,
        servico_id=servico.id if servico else None,
        senha=gerar_senha(db, vaga.unidade_id, circuito, vaga.inicio),
        codigo_acesso=gerar_codigo_acesso(db),
        canal=Canal(canal).value,
        circuito=circuito.value,
        origem=Origem.marcado.value,
        estado=E.marcado.value,  # estado inicial, definido so aqui
        excedente=False,
        hora_marcada=vaga.inicio,
    )
    db.add(episodio)
    db.flush()
    auditar(
        db,
        accao="marcar",
        entidade="episodio",
        entidade_id=episodio.id,
        detalhe={"vaga_id": vaga.id, "canal": episodio.canal},
    )
    return episodio


def cancelar(db: Session, episodio: models.Episodio) -> models.Episodio:
    """marcado -> cancelado, e a vaga fica libertada."""
    transitar(db, episodio, E.cancelado)
    if episodio.vaga_id is not None:
        vagas.libertar(db, episodio.vaga_id)
    return episodio


def remarcar(db: Session, episodio: models.Episodio, nova_vaga_id: int) -> models.Episodio:
    """Troca a vaga de um episodio `marcado` por outra da mesma unidade.

    Reserva primeiro a nova (pode dar ConflitoVaga) e so depois liberta a antiga.
    A senha so muda se a consulta passar para outro dia.
    """
    if E(episodio.estado) != E.marcado:
        raise TransicaoInvalida(
            "so se remarca um episodio marcado",
            {"episodio_id": episodio.id, "estado": episodio.estado},
        )
    if nova_vaga_id == episodio.vaga_id:
        raise RegraNegocio("a nova vaga e a mesma")

    nova = vagas.reservar(db, nova_vaga_id, TipoVaga.marcacao)
    if nova.unidade_id != episodio.unidade_id:
        raise RegraNegocio("para outra unidade, cancele e marque de novo")
    if nova.inicio < relogio.agora():
        raise RegraNegocio("a vaga ja passou", {"vaga_id": nova.id})

    antiga_id = episodio.vaga_id
    if antiga_id is not None:
        vagas.libertar(db, antiga_id)

    mudou_de_dia = (
        episodio.hora_marcada is None
        or dia_luanda(episodio.hora_marcada) != dia_luanda(nova.inicio)
    )
    episodio.vaga_id = nova.id
    episodio.hora_marcada = nova.inicio
    servico = _servico(db, nova.unidade_id, nova.especialidade)
    if servico is not None:
        episodio.servico_id = servico.id
        episodio.circuito = servico.circuito
    if mudou_de_dia:
        db.flush()
        episodio.senha = gerar_senha(
            db, episodio.unidade_id, episodio.circuito, nova.inicio, excluir_id=episodio.id
        )
    db.flush()
    auditar(
        db,
        accao="remarcar",
        entidade="episodio",
        entidade_id=episodio.id,
        detalhe={"vaga_anterior_id": antiga_id, "vaga_nova_id": nova.id},
    )
    return episodio


# --- Chegadas (fase 7c) ------------------------------------------------------------

# Estados em que o utente ja esta na unidade (nao se regista duas vezes).
ESTADOS_ACTIVOS = (E.presente, E.triado, E.chamado, E.em_atendimento)


def idade_em(nascimento: date | None, dia: date) -> int | None:
    if nascimento is None:
        return None
    return dia.year - nascimento.year - ((dia.month, dia.day) < (nascimento.month, nascimento.day))


def decidir_grupo(
    utente: models.Utente, escolhido: GrupoPrioritario | str | None
) -> GrupoPrioritario | None:
    """O balcao escolhe o grupo; se nao escolher, o idoso detecta-se pela idade."""
    if escolhido is not None:
        return GrupoPrioritario(escolhido)
    return prioridade_grupo.determinar_grupo(
        idade=idade_em(utente.data_nascimento, dia_luanda(relogio.agora())),
        idade_idoso=int(regras_clinicas().get("idade_idoso", 60)),
    )


def procurar_utente_por_documento(db: Session, numero_documento: str) -> models.Utente | None:
    doc_hash = crypto.hash_pesquisa(normalizar_documento(numero_documento))
    return db.execute(
        select(models.Utente).where(models.Utente.numero_documento_hash == doc_hash)
    ).scalar_one_or_none()


def _do_dia(consulta, dia: date):
    inicio, fim = _limites_dia_luanda(dia)
    return consulta.where(models.Episodio.hora_marcada >= inicio, models.Episodio.hora_marcada < fim)


def marcacao_do_dia(
    db: Session, unidade_id: int, *, senha: str | None = None, utente_id: int | None = None
) -> models.Episodio | None:
    """A marcacao de hoje (dia de Luanda) ainda por confirmar, por senha ou por utente."""
    consulta = select(models.Episodio).where(
        models.Episodio.unidade_id == unidade_id,
        models.Episodio.estado == E.marcado.value,
    )
    if senha is not None:
        consulta = consulta.where(models.Episodio.senha == senha.strip().upper())
    if utente_id is not None:
        consulta = consulta.where(models.Episodio.utente_id == utente_id)
    consulta = _do_dia(consulta, dia_luanda(relogio.agora()))
    return db.execute(
        consulta.order_by(models.Episodio.hora_marcada).limit(1).with_for_update()
    ).scalar_one_or_none()


def _garantir_nao_esta_na_fila(db: Session, unidade_id: int, utente_id: int) -> None:
    activo = db.execute(
        select(models.Episodio.id).where(
            models.Episodio.unidade_id == unidade_id,
            models.Episodio.utente_id == utente_id,
            models.Episodio.estado.in_([e.value for e in ESTADOS_ACTIVOS]),
        )
    ).first()
    if activo is not None:
        raise TransicaoInvalida("o utente ja esta na fila", {"episodio_id": activo[0]})


def confirmar_chegada(
    db: Session,
    episodio: models.Episodio,
    *,
    circuito: Circuito | str | None = None,
    grupo: GrupoPrioritario | str | None = None,
    utilizador_id: int | None = None,
    papel: Papel | str | None = None,
) -> models.Episodio:
    """Marcado que chega: passa a `presente`, ocupa a vaga, regista hora_chegada."""
    _garantir_nao_esta_na_fila(db, episodio.unidade_id, episodio.utente_id)
    utente = db.get(models.Utente, episodio.utente_id)
    transitar(db, episodio, E.presente, utilizador_id=utilizador_id, papel=papel)
    episodio.hora_chegada = relogio.agora()
    g = decidir_grupo(utente, grupo)
    episodio.grupo_prioritario = g.value if g else None
    if circuito is not None and Circuito(circuito).value != episodio.circuito:
        # Mudou de circuito no balcao: a letra da senha tem de acompanhar.
        episodio.circuito = Circuito(circuito).value
        db.flush()
        episodio.senha = gerar_senha(
            db, episodio.unidade_id, episodio.circuito, relogio.agora(), excluir_id=episodio.id
        )
    if episodio.vaga_id is not None:
        vagas.ocupar(db, episodio.vaga_id)
    db.flush()
    return episodio


def registar_espontaneo(
    db: Session,
    *,
    utente: models.Utente,
    unidade_id: int,
    especialidade: str,
    circuito: Circuito | str | None = None,
    grupo: GrupoPrioritario | str | None = None,
    canal: Canal | str = Canal.balcao,
    utilizador_id: int | None = None,
    papel: Papel | str | None = None,
) -> models.Episodio:
    """Chegada sem marcacao: nasce em `presente`. Nunca se recusa ninguem.

    Circuito normal: tenta uma vaga espontanea da hora actual; sem vaga, entra
    com `excedente = true`. Circuito rapido: nao consome vaga.
    """
    _garantir_nao_esta_na_fila(db, unidade_id, utente.id)
    agora = relogio.agora()
    servico = _servico(db, unidade_id, especialidade)
    circuito = Circuito(circuito or (servico.circuito if servico else Circuito.normal))

    vaga = None
    if circuito == Circuito.normal:
        vaga = vagas.ocupar_espontanea(db, unidade_id, especialidade, agora)
    g = decidir_grupo(utente, grupo)

    episodio = models.Episodio(
        utente_id=utente.id,
        unidade_id=unidade_id,
        vaga_id=vaga.id if vaga else None,
        servico_id=servico.id if servico else None,
        senha=gerar_senha(db, unidade_id, circuito, agora),
        codigo_acesso=gerar_codigo_acesso(db),
        canal=Canal(canal).value,
        circuito=circuito.value,
        origem=Origem.espontaneo.value,
        estado=E.presente.value,  # o espontaneo nasce presente (seccao 5.5)
        grupo_prioritario=g.value if g else None,
        excedente=circuito == Circuito.normal and vaga is None,
        hora_chegada=agora,
        criada_em=agora,
    )
    db.add(episodio)
    db.flush()
    auditar(
        db,
        accao="chegada_espontanea",
        entidade="episodio",
        entidade_id=episodio.id,
        utilizador_id=utilizador_id,
        papel=papel,
        detalhe={
            "vaga_id": episodio.vaga_id,
            "excedente": episodio.excedente,
            "circuito": episodio.circuito,
        },
    )
    return episodio


# --- Fila (fase 7d) -------------------------------------------------------------------

DURACAO_POR_DEFEITO_MIN = 12
MIN_ATENDIMENTOS_PARA_MEDIA_REAL = 10  # seccao 5.2


@dataclass
class LugarNaFila:
    """Um episodio na fila, ja ordenado, com a estimativa (seccao 5.1 e 5.2)."""

    episodio: models.Episodio
    item: motor_fila.ItemFila
    posicao: int
    minutos_estimados: int | None
    hora_estimada: datetime | None


@dataclass
class Fila:
    normal: list[LugarNaFila]  # triados, pela chave da seccao 5.1
    rapido: list[LugarNaFila]  # circuito rapido, por hora de chegada
    triagem: list[models.Episodio]  # presentes do circuito normal a espera de triagem


def obter_da_unidade(db: Session, episodio_id: int, unidade_id: int) -> models.Episodio:
    """Episodio da unidade de quem pede (bloqueado). Doutra unidade: 404."""
    ep = db.get(models.Episodio, episodio_id, with_for_update=True)
    if ep is None or ep.unidade_id != unidade_id:
        raise NaoEncontrado("episodio nao encontrado", {"episodio_id": episodio_id})
    return ep


def medicos_activos(db: Session, unidade_id: int) -> int:
    return db.execute(
        select(func.count())
        .select_from(models.Profissional)
        .where(
            models.Profissional.unidade_id == unidade_id,
            models.Profissional.papel == Papel.medico.value,
            models.Profissional.activo.is_(True),
        )
    ).scalar_one()


def duracao_media_min(db: Session, unidade_id: int, circuito: Circuito | str) -> float:
    """Media real de hoje depois de 10 atendimentos concluidos; antes, a do servico."""
    inicio, fim = _limites_dia_luanda(dia_luanda(relogio.agora()))
    duracoes = db.execute(
        select(models.Atendimento.inicio, models.Atendimento.fim)
        .join(models.Episodio, models.Episodio.id == models.Atendimento.episodio_id)
        .where(
            models.Episodio.unidade_id == unidade_id,
            models.Episodio.circuito == Circuito(circuito).value,
            models.Atendimento.inicio.is_not(None),
            models.Atendimento.fim >= inicio,
            models.Atendimento.fim < fim,
        )
    ).all()
    if len(duracoes) >= MIN_ATENDIMENTOS_PARA_MEDIA_REAL:
        return sum((f - i).total_seconds() / 60 for i, f in duracoes) / len(duracoes)
    configurada = db.execute(
        select(func.avg(models.Servico.duracao_media_min)).where(
            models.Servico.unidade_id == unidade_id,
            models.Servico.circuito == Circuito(circuito).value,
        )
    ).scalar_one()
    return float(configurada) if configurada else float(DURACAO_POR_DEFEITO_MIN)


def _item(ep: models.Episodio, regras: dict) -> motor_fila.ItemFila:
    prioridade = Prioridade(ep.triagem.prioridade) if ep.triagem else Prioridade.verde
    return motor_fila.construir_item(
        id=ep.id,
        prioridade=prioridade,
        origem=Origem(ep.origem),
        hora_chegada=ep.hora_chegada,
        hora_marcada=ep.hora_marcada,
        hora_triagem=ep.triagem.criada_em if ep.triagem else None,
        tempos_alvo=regras["tempos_alvo_min"],
        reducao_min=prioridade_grupo.reducao_minutos(
            ep.grupo_prioritario, int(regras.get("reducao_grupo_min", 30))
        ),
        circuito=Circuito(ep.circuito),
    )


def _com_estimativa(
    itens: list[motor_fila.ItemFila], por_id: dict, duracao: float, medicos: int
) -> list[LugarNaFila]:
    agora = relogio.agora()
    lugares = []
    for i, item in enumerate(itens):
        minutos = motor_fila.estimar_hora(i, duracao, medicos)
        lugares.append(
            LugarNaFila(
                episodio=por_id[item.id],
                item=item,
                posicao=i + 1,
                minutos_estimados=minutos,
                hora_estimada=agora + timedelta(minutes=minutos) if minutos is not None else None,
            )
        )
    return lugares


def fila_da_unidade(db: Session, unidade_id: int) -> Fila:
    """Le os episodios activos e entrega a ordenacao ao motor da fila (puro)."""
    regras = regras_clinicas()
    eps = db.execute(
        select(models.Episodio)
        .options(selectinload(models.Episodio.triagem), selectinload(models.Episodio.utente))
        .where(
            models.Episodio.unidade_id == unidade_id,
            models.Episodio.estado.in_([E.presente.value, E.triado.value]),
        )
    ).scalars().all()
    normal = [e for e in eps if e.circuito == Circuito.normal.value and e.estado == E.triado.value]
    rapido = [e for e in eps if e.circuito == Circuito.rapido.value and e.estado == E.presente.value]
    triagem = sorted(
        (e for e in eps if e.circuito == Circuito.normal.value and e.estado == E.presente.value),
        key=lambda e: (e.hora_chegada, e.id),
    )
    medicos = medicos_activos(db, unidade_id)
    por_id = {e.id: e for e in eps}
    return Fila(
        normal=_com_estimativa(
            motor_fila.ordenar([_item(e, regras) for e in normal]),
            por_id,
            duracao_media_min(db, unidade_id, Circuito.normal),
            medicos,
        ),
        rapido=_com_estimativa(
            motor_fila.ordenar_rapido([_item(e, regras) for e in rapido]),
            por_id,
            duracao_media_min(db, unidade_id, Circuito.rapido),
            medicos,
        ),
        triagem=triagem,
    )


def lugar_de(fila: Fila, episodio_id: int) -> LugarNaFila | None:
    for lugar in (*fila.normal, *fila.rapido):
        if lugar.episodio.id == episodio_id:
            return lugar
    return None


# --- Triagem e «Da Tempo» ---------------------------------------------------------------


def triar(
    db: Session,
    episodio: models.Episodio,
    *,
    prioridade: Prioridade | str,
    enfermeiro_id: int,
    temperatura: float | None = None,
    oxigenio: float | None = None,
    pulso: int | None = None,
    peso: float | None = None,
    sinais_perigo: list[str] | None = None,
    sintomas: list[str] | None = None,
) -> tuple[models.Triagem, list[adiantar.Sugestao]]:
    """Primeira triagem (presente -> triado) ou reavaliacao de quem ja esta triado.

    A prioridade e sempre a do enfermeiro: o sistema nunca a muda sozinho.
    Numa reavaliacao, a auditoria guarda o valor anterior e o novo.
    Vermelho e laranja nunca consomem vaga: uma espontanea fica libertada.
    Devolve a triagem e as sugestoes do «Da Tempo» (nunca pede sozinho).
    """
    prioridade = Prioridade(prioridade)
    if episodio.circuito == Circuito.rapido.value:
        raise RegraNegocio("o circuito rapido nao tem triagem")

    triagem = episodio.triagem
    if triagem is None:
        transitar(db, episodio, E.triado, utilizador_id=enfermeiro_id, papel=Papel.enfermeiro)
        triagem = models.Triagem(
            episodio_id=episodio.id,
            prioridade=prioridade.value,
            temperatura=temperatura,
            oxigenio=oxigenio,
            pulso=pulso,
            peso=peso,
            sinais_perigo=sinais_perigo or [],
            enfermeiro_id=enfermeiro_id,
            criada_em=relogio.agora(),
        )
        db.add(triagem)
        episodio.triagem = triagem
    else:
        if E(episodio.estado) != E.triado:
            raise TransicaoInvalida(
                "so se reavalia quem ainda espera", {"episodio_id": episodio.id}
            )
        anterior = triagem.prioridade
        triagem.prioridade = prioridade.value
        triagem.temperatura = temperatura if temperatura is not None else triagem.temperatura
        triagem.oxigenio = oxigenio if oxigenio is not None else triagem.oxigenio
        triagem.pulso = pulso if pulso is not None else triagem.pulso
        triagem.peso = peso if peso is not None else triagem.peso
        if sinais_perigo is not None:
            triagem.sinais_perigo = sinais_perigo
        if anterior != prioridade.value:
            auditar(
                db,
                accao="mudar_prioridade",
                entidade="triagem",
                entidade_id=triagem.id,
                utilizador_id=enfermeiro_id,
                papel=Papel.enfermeiro,
                detalhe={"prioridade_anterior": anterior, "prioridade_nova": prioridade.value},
            )

    episodio.aviso = None  # o enfermeiro ja viu o utente
    episodio.aviso_em = None

    if (
        prioridade in PRIORIDADES_URGENTES
        and episodio.origem == Origem.espontaneo.value
        and episodio.vaga_id is not None
    ):
        vagas.libertar(db, episodio.vaga_id)
        episodio.vaga_id = None
    db.flush()

    lugar = lugar_de(fila_da_unidade(db, episodio.unidade_id), episodio.id)
    pedidos = db.execute(
        select(models.Exame.tipo).where(models.Exame.episodio_id == episodio.id)
    ).scalars().all()
    sugestoes = adiantar.sugerir(
        prioridade=prioridade,
        sintomas=sintomas_da_triagem(sintomas, triagem.temperatura),
        hora_estimada=lugar.hora_estimada if lugar else None,
        agora=relogio.agora(),
        # Unidade sem «Da Tempo» (nivel 1, sem laboratorio): nada a sugerir.
        exames_config=regras_clinicas().get("exames", {})
        if perfis.tem(db.get(models.Unidade, episodio.unidade_id), "dar_tempo")
        else {},
        exames_pedidos=pedidos,
    )
    return triagem, sugestoes


def sintomas_da_triagem(sintomas: list[str] | None, temperatura: float | None) -> list[str]:
    """Os sintomas indicados, mais "febre" se a temperatura chegar ao limiar da config."""
    resultado = list(sintomas or [])
    limiar = regras_clinicas().get("febre_a_partir_de_c")
    if temperatura is not None and limiar is not None and temperatura >= float(limiar):
        if "febre" not in resultado:
            resultado.append("febre")
    return resultado


# --- Exames ---------------------------------------------------------------------------


def pedir_exame(
    db: Session,
    episodio: models.Episodio,
    *,
    tipo: str,
    sugerido_pelo_sistema: bool,
    enfermeiro_id: int,
) -> models.Exame:
    """Quem pede e sempre o enfermeiro; a sugestao do sistema fica registada."""
    if E(episodio.estado) not in ESTADOS_ACTIVOS:
        raise TransicaoInvalida("o episodio ja nao esta na unidade", {"episodio_id": episodio.id})
    perfis.exigir(db.get(models.Unidade, episodio.unidade_id), "exames")
    exame = models.Exame(
        episodio_id=episodio.id,
        tipo=tipo.strip().lower(),
        estado=EstadoExame.pedido.value,
        sugerido_pelo_sistema=sugerido_pelo_sistema,
        pedido_por=enfermeiro_id,
        pedido_em=relogio.agora(),
    )
    db.add(exame)
    db.flush()
    auditar(
        db,
        accao="pedir_exame",
        entidade="exame",
        entidade_id=exame.id,
        utilizador_id=enfermeiro_id,
        papel=Papel.enfermeiro,
        detalhe={
            "episodio_id": episodio.id,
            "tipo": exame.tipo,
            "sugerido_pelo_sistema": sugerido_pelo_sistema,
        },
    )
    return exame


def obter_exame_da_unidade(db: Session, exame_id: int, unidade_id: int) -> models.Exame:
    exame = db.get(models.Exame, exame_id, with_for_update=True)
    if exame is None or db.get(models.Episodio, exame.episodio_id).unidade_id != unidade_id:
        raise NaoEncontrado("exame nao encontrado", {"exame_id": exame_id})
    return exame


def decidir_exame(
    db: Session, exame: models.Exame, *, autorizar: bool, medico_id: int
) -> models.Exame:
    """O medico autoriza (em_curso) ou recusa (recusado) o exame pedido na triagem."""
    if exame.estado != EstadoExame.pedido.value:
        raise TransicaoInvalida("o exame ja foi decidido", {"exame_id": exame.id})
    exame.estado = (EstadoExame.em_curso if autorizar else EstadoExame.recusado).value
    exame.decidido_por = medico_id
    exame.decidido_em = relogio.agora()
    db.flush()
    auditar(
        db,
        accao="autorizar_exame" if autorizar else "recusar_exame",
        entidade="exame",
        entidade_id=exame.id,
        utilizador_id=medico_id,
        papel=Papel.medico,
        detalhe={"episodio_id": exame.episodio_id, "tipo": exame.tipo},
    )
    return exame


def registar_resultado(
    db: Session, exame: models.Exame, *, resultado: str, enfermeiro_id: int
) -> models.Exame:
    if exame.estado == EstadoExame.pronto.value:
        raise TransicaoInvalida("o resultado ja foi registado", {"exame_id": exame.id})
    if exame.estado == EstadoExame.recusado.value:
        raise TransicaoInvalida("o medico recusou este exame", {"exame_id": exame.id})
    exame.estado = EstadoExame.pronto.value
    exame.resultado = resultado.strip()
    exame.resultado_em = relogio.agora()
    db.flush()
    auditar(
        db,
        accao="resultado_exame",
        entidade="exame",
        entidade_id=exame.id,
        utilizador_id=enfermeiro_id,
        papel=Papel.enfermeiro,
        detalhe={"episodio_id": exame.episodio_id},  # o resultado nao vai para a auditoria
    )
    return exame


# --- Chamar, iniciar, concluir, desistir -------------------------------------------------


@lru_cache(maxsize=1)
def motivos_validos() -> frozenset[str]:
    with open(PASTA_CONFIG / "motivos.json", encoding="utf-8") as f:
        return frozenset(m["codigo"] for m in json.load(f)["motivos"])


def chamar_proximo(
    db: Session,
    *,
    unidade_id: int,
    medico_id: int,
    consultorio: str | None = None,
    circuito: Circuito | str = Circuito.normal,
) -> models.Episodio | None:
    """Chama o primeiro da fila do circuito. None se a fila estiver vazia.

    Dois medicos a chamar ao mesmo tempo nunca recebem o mesmo utente: cada
    candidato e bloqueado com SKIP LOCKED e o estado volta a conferir-se.
    """
    circuito = Circuito(circuito)
    medico = db.get(models.Profissional, medico_id)
    consultorio = (consultorio or (medico.consultorio if medico else None) or "").strip()
    if not consultorio:
        raise RegraNegocio("indique o consultorio")

    fila = fila_da_unidade(db, unidade_id)
    candidatos = fila.normal if circuito == Circuito.normal else fila.rapido
    esperado = E.triado if circuito == Circuito.normal else E.presente
    for lugar in candidatos:
        ep = db.execute(
            select(models.Episodio)
            .where(models.Episodio.id == lugar.episodio.id, models.Episodio.estado == esperado.value)
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
        if ep is None:
            continue
        transitar(db, ep, E.chamado, utilizador_id=medico_id, papel=Papel.medico)
        ep.hora_chamada = relogio.agora()
        db.add(models.Atendimento(episodio_id=ep.id, medico_id=medico_id, consultorio=consultorio))
        db.flush()
        return ep
    return None


def atendimento_de(db: Session, episodio: models.Episodio) -> models.Atendimento:
    atendimento = db.execute(
        select(models.Atendimento).where(models.Atendimento.episodio_id == episodio.id)
    ).scalar_one_or_none()
    if atendimento is None:
        raise TransicaoInvalida("o episodio nao foi chamado", {"episodio_id": episodio.id})
    return atendimento


def iniciar_atendimento(db: Session, episodio: models.Episodio, *, medico_id: int) -> models.Atendimento:
    """chamado -> em_atendimento: o utente entrou no consultorio."""
    atendimento = atendimento_de(db, episodio)
    transitar(db, episodio, E.em_atendimento, utilizador_id=medico_id, papel=Papel.medico)
    atendimento.inicio = relogio.agora()
    atendimento.medico_id = medico_id
    db.flush()
    return atendimento


@lru_cache(maxsize=1)
def destinos_validos() -> frozenset[str]:
    with open(PASTA_CONFIG / "destinos.json", encoding="utf-8") as f:
        return frozenset(d["codigo"] for d in json.load(f)["destinos"])


def concluir(
    db: Session,
    episodio: models.Episodio,
    *,
    motivo_confirmado: str,
    medico_id: int,
    destino: str | None = None,
    notas: str | None = None,
) -> models.Atendimento:
    """em_atendimento -> concluido, com um motivo de config/motivos.json.

    O destino (config/destinos.json) e as notas sao opcionais. As notas sao dados
    clinicos: guardam-se no atendimento e nunca vao para a auditoria.
    """
    if motivo_confirmado not in motivos_validos():
        raise RegraNegocio("motivo desconhecido", {"motivo": motivo_confirmado})
    if destino and destino not in destinos_validos():
        raise RegraNegocio("destino desconhecido", {"destino": destino})
    atendimento = atendimento_de(db, episodio)
    transitar(db, episodio, E.concluido, utilizador_id=medico_id, papel=Papel.medico)
    atendimento.fim = relogio.agora()
    atendimento.motivo_confirmado = motivo_confirmado
    atendimento.destino = destino or None
    atendimento.notas = (notas or "").strip() or None
    db.flush()
    return atendimento


# --- Prioridade no consultorio, avisos ao enfermeiro e correccao de dados ---------------

# Um aviso repetido do mesmo tipo dentro deste tempo nao volta a tocar no hospital.
AVISO_REPETIDO_MIN = 10


def mudar_prioridade(
    db: Session, episodio: models.Episodio, *, prioridade: Prioridade | str, medico_id: int
) -> tuple[str, str]:
    """O medico muda a cor de quem ja foi triado (decisao humana, auditada).

    O sistema nunca muda a prioridade sozinho (regra 8): esta e sempre de alguem.
    Devolve (anterior, nova).
    """
    prioridade = Prioridade(prioridade)
    estado = E(episodio.estado)
    if episodio.triagem is None or estado not in (E.triado, E.chamado, E.em_atendimento):
        raise TransicaoInvalida(
            "so se muda a prioridade de quem ja foi triado", {"estado": episodio.estado}
        )
    anterior = episodio.triagem.prioridade
    if anterior == prioridade.value:
        return anterior, anterior
    episodio.triagem.prioridade = prioridade.value
    auditar(
        db,
        accao="mudar_prioridade",
        entidade="triagem",
        entidade_id=episodio.triagem.id,
        utilizador_id=medico_id,
        papel=Papel.medico,
        detalhe={"prioridade_anterior": anterior, "prioridade_nova": prioridade.value},
    )
    db.flush()
    return anterior, prioridade.value


def avisar_enfermeiro(
    db: Session,
    episodio: models.Episodio,
    *,
    motivo: MotivoAviso | str,
    utilizador_id: int | None = None,
    papel: Papel | str | None = None,
) -> bool:
    """Marca o utente para o enfermeiro ver ja. Devolve False se for um aviso
    repetido (mesmo motivo ha menos de AVISO_REPETIDO_MIN): nao volta a tocar."""
    motivo = MotivoAviso(motivo)
    if E(episodio.estado) not in (E.presente, E.triado):
        raise TransicaoInvalida(
            "o aviso e para quem ainda espera", {"estado": episodio.estado}
        )
    agora = relogio.agora()
    if (
        episodio.aviso == motivo.value
        and episodio.aviso_em is not None
        and agora - episodio.aviso_em < timedelta(minutes=AVISO_REPETIDO_MIN)
    ):
        return False
    episodio.aviso = motivo.value
    episodio.aviso_em = agora
    auditar(
        db,
        accao="aviso_enfermeiro",
        entidade="episodio",
        entidade_id=episodio.id,
        utilizador_id=utilizador_id,
        papel=papel,
        detalhe={"motivo": motivo.value},
    )
    db.flush()
    return True


def corrigir_utente(
    db: Session,
    episodio: models.Episodio,
    *,
    nome: str,
    data_nascimento: date | None = None,
    telefone: str | None = None,
    tipo_documento: TipoDocumento | str = TipoDocumento.nenhum,
    numero_documento: str | None = None,
    grupo: GrupoPrioritario | str | None = None,
    utilizador_id: int,
    papel: Papel | str,
) -> models.Utente:
    """O balcao corrige os dados do utente deste episodio (sempre cifrados).

    Telefone e documento vazios mantem o que ja estava. A auditoria guarda so os
    nomes dos campos alterados, nunca os valores.
    """
    if E(episodio.estado) in (E.concluido, E.faltou, E.desistiu, E.cancelado):
        raise TransicaoInvalida("este episodio ja terminou", {"estado": episodio.estado})
    utente = db.get(models.Utente, episodio.utente_id)
    alterados: list[str] = []

    if nome.strip() and nome.strip() != utente.nome:
        utente.nome = nome.strip()
        alterados.append("nome")
    if data_nascimento and data_nascimento != utente.data_nascimento:
        utente.data_nascimento = data_nascimento
        alterados.append("data_nascimento")
    if telefone:
        tel = normalizar_telefone(telefone)
        if crypto.hash_pesquisa(tel) != utente.telefone_hash:
            utente.telefone_cifrado = crypto.cifrar(tel)
            utente.telefone_hash = crypto.hash_pesquisa(tel)
            alterados.append("telefone")

    tipo_documento = TipoDocumento(tipo_documento)
    if tipo_documento == TipoDocumento.nenhum:
        if utente.tipo_documento != TipoDocumento.nenhum.value:
            utente.tipo_documento = TipoDocumento.nenhum.value
            utente.numero_documento_cifrado = None
            utente.numero_documento_hash = None
            alterados.append("documento")
    elif numero_documento:
        doc = normalizar_documento(numero_documento)
        doc_hash = crypto.hash_pesquisa(doc)
        outro = db.execute(
            select(models.Utente.id).where(
                models.Utente.numero_documento_hash == doc_hash, models.Utente.id != utente.id
            )
        ).scalar_one_or_none()
        if outro is not None:
            raise RegraNegocio("esse documento ja pertence a outro utente")
        if doc_hash != utente.numero_documento_hash or tipo_documento.value != utente.tipo_documento:
            utente.tipo_documento = tipo_documento.value
            utente.numero_documento_cifrado = crypto.cifrar(doc)
            utente.numero_documento_hash = doc_hash
            alterados.append("documento")
    elif tipo_documento.value != utente.tipo_documento:
        if utente.numero_documento_hash is None:
            raise RegraNegocio("falta o numero do documento")
        utente.tipo_documento = tipo_documento.value
        alterados.append("documento")

    if E(episodio.estado) in (E.marcado, E.presente, E.triado):
        escolhido = decidir_grupo(utente, grupo)
        novo_grupo = escolhido.value if escolhido else None
        if novo_grupo != episodio.grupo_prioritario:
            episodio.grupo_prioritario = novo_grupo
            alterados.append("grupo_prioritario")

    if alterados:
        auditar(
            db,
            accao="corrigir_utente",
            entidade="episodio",
            entidade_id=episodio.id,
            utilizador_id=utilizador_id,
            papel=papel,
            detalhe={"campos": alterados},
        )
    db.flush()
    return utente


def desistir(
    db: Session,
    episodio: models.Episodio,
    *,
    utilizador_id: int | None,
    papel: Papel | str | None,
) -> models.Episodio:
    """Sem utilizador nem papel: foi o proprio utente, pela sua ligacao."""
    return transitar(db, episodio, E.desistiu, utilizador_id=utilizador_id, papel=papel)


# --- Avaliacao anonima (fase 10) ---------------------------------------------------------

# So quem ja saiu da unidade avalia (tambem quem desistiu: e quem mais tem a dizer).
ESTADOS_QUE_AVALIAM = (E.concluido, E.desistiu)


def semana_iso(instante: datetime) -> str:
    ano, semana, _ = dia_luanda(instante).isocalendar()
    return f"{ano}-W{semana:02d}"


def avaliar(db: Session, *, codigo_acesso: str, nota: int, comentario: str | None) -> str:
    """Grava uma avaliacao anonima e devolve a semana (seccao 5.7).

    O codigo_acesso so serve para marcar `avaliacao_pedida` (nao avaliar duas
    vezes). Para `avaliacoes` vai so a unidade, a semana, a nota e o
    comentario: nem episodio_id nem hora exacta. De proposito, NAO se audita:
    uma linha de auditoria com o episodio e a hora desfaria o anonimato.
    """
    if not 1 <= nota <= 5:
        raise RegraNegocio("a nota vai de 1 a 5")
    ep = db.execute(
        select(models.Episodio)
        .where(models.Episodio.codigo_acesso == codigo_acesso.strip().upper())
        .with_for_update()
    ).scalar_one_or_none()
    if ep is None:
        raise NaoEncontrado("codigo desconhecido")
    if E(ep.estado) not in ESTADOS_QUE_AVALIAM:
        raise TransicaoInvalida("so se avalia depois de sair da unidade")
    if ep.avaliacao_pedida:
        raise TransicaoInvalida("este codigo ja avaliou")

    ep.avaliacao_pedida = True
    semana = semana_iso(relogio.agora())
    db.add(
        models.Avaliacao(
            unidade_id=ep.unidade_id,
            semana=semana,
            nota=nota,
            comentario=(comentario or "").strip() or None,
        )
    )
    db.flush()
    return semana
