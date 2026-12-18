"""GET /painel/{unidade_id} (direccao): indicadores do dia da sua unidade."""

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import models
from app.auth import Sessao
from app.deps import exigir_papel, obter_db
from app.enums import Papel
from app.erros import NaoEncontrado, PapelProibido
from app.services import painel

router = APIRouter(tags=["painel"])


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
