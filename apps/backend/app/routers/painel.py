"""Paineis da direccao: o dia da unidade, a previsao da procura e, como maquete
para o Ministerio, os totais por municipio (fase 13)."""

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import models
from app.auth import Sessao
from app.deps import exigir_papel, obter_db
from app.enums import Papel
from app.erros import NaoEncontrado, PapelProibido
from app.services import painel, previsao

router = APIRouter(tags=["painel"])


@router.get("/painel/municipios")
def ver_por_municipio(
    dia: date | None = Query(default=None, description="Dia de Luanda; por defeito, hoje"),
    db: Session = Depends(obter_db),
    _: Sessao = Depends(exigir_papel(Papel.direccao)),
) -> dict:
    """Maquete do painel do Ministerio: so totais por municipio (motivos com
    menos de 5 casos escondidos). Sem papel proprio ainda: abre-se a direccao."""
    return painel.por_municipio(db, dia)


@router.get("/painel/{unidade_id}/previsao")
def ver_previsao(
    unidade_id: int,
    dia: date | None = Query(default=None, description="Dia a prever; por defeito, hoje"),
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.direccao)),
) -> dict:
    """Chegadas esperadas por hora, pela media do mesmo dia da semana."""
    if unidade_id != quem.unidade_id:
        raise PapelProibido("so o painel da sua unidade")
    if db.get(models.Unidade, unidade_id) is None:
        raise NaoEncontrado("unidade nao encontrada")
    return previsao.procura(db, unidade_id, dia)


@router.get("/painel/{unidade_id}")
def ver_painel(
    unidade_id: int,
    dia: date | None = Query(default=None, description="Dia de Luanda; por defeito, hoje"),
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.direccao)),
) -> dict:
    if unidade_id != quem.unidade_id:
        raise PapelProibido("so o painel da sua unidade")
    unidade = db.get(models.Unidade, unidade_id)
    if unidade is None:
        raise NaoEncontrado("unidade nao encontrada")
    return painel.indicadores(db, unidade, dia)
