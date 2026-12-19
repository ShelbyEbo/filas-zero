"""Vagas: quota 60/40, listagem, reserva com bloqueio de linha (seccao 5.4).

- Geracao: por hora, N vagas, round(N x quota) do tipo `marcacao` e o resto
  `espontanea` (10 vagas: 6 e 4). A quota vem de `unidades.quota_marcacao`.
- Reserva: SELECT ... FOR UPDATE na vaga, dentro da transaccao de quem chama.
  Se ja nao estiver livre, levanta ConflitoVaga (409) com as tres proximas
  vagas livres do mesmo tipo.
- Uma vaga `libertada` (falta ou cancelamento) serve para qualquer tipo.
- Chegada sem marcacao: tenta ocupar uma vaga espontanea da hora actual; se
  nao houver, devolve None e quem chama regista `excedente = true`. Nunca recusa.
- Vermelho e laranja nunca consomem vaga (decidido por quem chama).

Os servicos nunca fazem commit (regra de ouro 5): o router faz commit.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app import models
from app.enums import EstadoVaga, TipoVaga
from app.erros import ConflitoVaga, NaoEncontrado
from app.services import perfis, relogio

# Estados em que uma vaga ainda pode ser reservada ou ocupada.
_DISPONIVEIS = (EstadoVaga.livre.value, EstadoVaga.libertada.value)

N_ALTERNATIVAS = 3


def distribuir(n_vagas: int, quota_marcacao: float) -> tuple[int, int]:
    """(marcacao, espontanea) para N vagas numa hora. 10 x 0.60 -> (6, 4)."""
    n_marcacao = round(n_vagas * float(quota_marcacao))
    return n_marcacao, n_vagas - n_marcacao


def gerar_vagas(
    db: Session,
    unidade: models.Unidade,
    especialidade: str,
    dia: date,
    horas: Iterable[int],
    vagas_por_hora: int,
) -> list[models.Vaga]:
    """Cria as vagas do dia, hora a hora, respeitando a quota da unidade."""
    n_marcacao, _ = distribuir(vagas_por_hora, unidade.quota_marcacao)
    criadas: list[models.Vaga] = []
    for hora in horas:
        inicio = datetime.combine(dia, time(hora, 0), tzinfo=timezone.utc)
        for n in range(vagas_por_hora):
            tipo = TipoVaga.marcacao if n < n_marcacao else TipoVaga.espontanea
            vaga = models.Vaga(
                unidade_id=unidade.id,
                especialidade=especialidade,
                inicio=inicio,
                tipo=tipo.value,
                estado=EstadoVaga.livre.value,
            )
            db.add(vaga)
            criadas.append(vaga)
    db.flush()
    return criadas


def _filtro_disponivel(tipo: TipoVaga | str | None):
    """Livre do tipo pedido, ou libertada (de qualquer tipo)."""
    if tipo is None:
        return models.Vaga.estado.in_(_DISPONIVEIS)
    return or_(
        and_(
            models.Vaga.estado == EstadoVaga.livre.value,
            models.Vaga.tipo == TipoVaga(tipo).value,
        ),
        models.Vaga.estado == EstadoVaga.libertada.value,
    )


def listar_livres(
    db: Session,
    *,
    unidade_ids: Iterable[int] | None = None,
    especialidade: str | None = None,
    tipo: TipoVaga | str | None = None,
    desde: datetime | None = None,
    limite: int | None = None,
    excluir_id: int | None = None,
) -> list[models.Vaga]:
    """Vagas ainda disponiveis a partir de `desde` (por defeito, agora)."""
    desde = desde or relogio.agora()
    consulta = select(models.Vaga).where(
        _filtro_disponivel(tipo), models.Vaga.inicio >= desde
    )
    if unidade_ids is not None:
        consulta = consulta.where(models.Vaga.unidade_id.in_(list(unidade_ids)))
    if especialidade is not None:
        consulta = consulta.where(models.Vaga.especialidade == especialidade)
    if excluir_id is not None:
        consulta = consulta.where(models.Vaga.id != excluir_id)
    consulta = consulta.order_by(models.Vaga.inicio, models.Vaga.id)
    if limite is not None:
        consulta = consulta.limit(limite)
    return list(db.execute(consulta).scalars())


def alternativas(db: Session, vaga: models.Vaga, tipo: TipoVaga | str | None = None) -> list[dict]:
    """As tres proximas vagas livres do mesmo tipo, unidade e especialidade."""
    livres = listar_livres(
        db,
        unidade_ids=[vaga.unidade_id],
        especialidade=vaga.especialidade,
        tipo=tipo or vaga.tipo,
        limite=N_ALTERNATIVAS,
        excluir_id=vaga.id,
    )
    return [
        {"id": v.id, "inicio": v.inicio.isoformat(), "tipo": v.tipo} for v in livres
    ]


def _bloquear(db: Session, vaga_id: int) -> models.Vaga:
    """SELECT ... FOR UPDATE: espera se outra transaccao tiver a linha."""
    vaga = db.execute(
        select(models.Vaga)
        .where(models.Vaga.id == vaga_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if vaga is None:
        raise NaoEncontrado("vaga nao encontrada", {"vaga_id": vaga_id})
    return vaga


def reservar(db: Session, vaga_id: int, tipo: TipoVaga | str = TipoVaga.marcacao) -> models.Vaga:
    """Reserva a vaga com bloqueio de linha, ou levanta ConflitoVaga com alternativas."""
    vaga = _bloquear(db, vaga_id)
    livre_do_tipo = vaga.estado == EstadoVaga.livre.value and vaga.tipo == TipoVaga(tipo).value
    if not (livre_do_tipo or vaga.estado == EstadoVaga.libertada.value):
        raise ConflitoVaga(
            "a vaga ja nao esta livre",
            {"vaga_id": vaga.id, "alternativas": alternativas(db, vaga, tipo)},
        )
    vaga.estado = EstadoVaga.reservada.value
    db.flush()
    return vaga


def ocupar(db: Session, vaga_id: int) -> models.Vaga:
    """Vaga reservada (ou ainda disponivel) passa a ocupada, na chegada."""
    vaga = _bloquear(db, vaga_id)
    if vaga.estado not in (EstadoVaga.reservada.value, *_DISPONIVEIS):
        raise ConflitoVaga("a vaga ja esta ocupada", {"vaga_id": vaga.id})
    vaga.estado = EstadoVaga.ocupada.value
    db.flush()
    return vaga


def ocupar_espontanea(
    db: Session, unidade_id: int, especialidade: str, agora: datetime | None = None
) -> models.Vaga | None:
    """Chegada sem marcacao: ocupa uma vaga espontanea (ou libertada) da hora actual.

    Devolve None se nao houver: quem chama regista `excedente = true`.
    SKIP LOCKED evita que duas chegadas em simultaneo fiquem com a mesma vaga.
    """
    agora = agora or relogio.agora()
    inicio_hora = agora.replace(minute=0, second=0, microsecond=0)
    vaga = db.execute(
        select(models.Vaga)
        .where(
            models.Vaga.unidade_id == unidade_id,
            models.Vaga.especialidade == especialidade,
            models.Vaga.inicio >= inicio_hora,
            models.Vaga.inicio < inicio_hora + timedelta(hours=1),
            _filtro_disponivel(TipoVaga.espontanea),
        )
        .order_by(models.Vaga.inicio, models.Vaga.id)
        .limit(1)
        .with_for_update(skip_locked=True)
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if vaga is None:
        return None
    vaga.estado = EstadoVaga.ocupada.value
    db.flush()
    return vaga


def libertar(db: Session, vaga_id: int) -> models.Vaga:
    """Falta ou cancelamento: a vaga fica `libertada`, utilizavel por qualquer tipo."""
    vaga = _bloquear(db, vaga_id)
    vaga.estado = EstadoVaga.libertada.value
    db.flush()
    return vaga


def listar_para_marcacao(
    db: Session,
    *,
    especialidade: str | None = None,
    municipio: str | None = None,
    limite: int = 50,
) -> list[tuple[models.Vaga, models.Unidade]]:
    """GET /vagas publico: vagas de marcacao (ou libertadas) a partir de agora."""
    consulta = (
        select(models.Vaga, models.Unidade)
        .join(models.Unidade, models.Unidade.id == models.Vaga.unidade_id)
        .where(_filtro_disponivel(TipoVaga.marcacao), models.Vaga.inicio >= relogio.agora())
    )
    sem_marcacao = [
        u.id for u in db.scalars(select(models.Unidade)) if not perfis.tem(u, "marcacao")
    ]
    if sem_marcacao:
        consulta = consulta.where(models.Unidade.id.not_in(sem_marcacao))
    if especialidade:
        consulta = consulta.where(models.Vaga.especialidade == especialidade)
    if municipio:
        consulta = consulta.where(func.lower(models.Unidade.municipio) == municipio.strip().lower())
    consulta = consulta.order_by(models.Vaga.inicio, models.Vaga.id).limit(limite)
    return [(v, u) for v, u in db.execute(consulta).all()]
