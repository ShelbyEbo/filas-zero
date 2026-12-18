"""Demonstracao (so com DEMO_MODE): reiniciar o seed, cenarios e relogio.

Fora de DEMO_MODE todas as rotas respondem 404, como se nao existissem
(checklist de seguranca, seccao 8). Os cenarios publicam FilaActualizada para
que os ecras ligados mudem logo.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import seed
from app.config import definicoes
from app.deps import obter_db
from app.erros import NaoEncontrado, RegraNegocio
from app.schemas import PedidoAvancarRelogio, PedidoFixarRelogio, RespostaRelogio
from app.services import relogio, tempo_real


def _so_em_demo() -> None:
    if not definicoes.DEMO_MODE:
        raise NaoEncontrado("nao encontrado")


router = APIRouter(prefix="/demo", tags=["demo"], dependencies=[Depends(_so_em_demo)])


def _relogio() -> RespostaRelogio:
    return RespostaRelogio(agora=relogio.agora(), fixo=relogio.esta_fixo())


@router.post("/reiniciar")
def reiniciar(db: Session = Depends(obter_db)) -> dict:
    contagens = seed.reiniciar(db)
    db.commit()
    for unidade_id in seed.unidades_ids(db):
        tempo_real.fila_actualizada(db, unidade_id)
    return {"reiniciado": True, "contagens": contagens}


@router.post("/cenario/{nome}")
def cenario(nome: str, db: Session = Depends(obter_db)) -> dict:
    if nome not in seed.CENARIOS:
        raise RegraNegocio("cenario desconhecido", {"cenarios": sorted(seed.CENARIOS)})
    resultado = seed.CENARIOS[nome](db)
    db.commit()
    tempo_real.fila_actualizada(db, resultado["unidade_id"])
    return resultado


@router.get("/relogio", response_model=RespostaRelogio)
def ver_relogio() -> RespostaRelogio:
    return _relogio()


@router.post("/relogio/fixar", response_model=RespostaRelogio)
def fixar(pedido: PedidoFixarRelogio) -> RespostaRelogio:
    if pedido.instante.tzinfo is None:
        raise RegraNegocio("o instante tem de ter fuso horario")
    relogio.fixar(pedido.instante)
    return _relogio()


@router.post("/relogio/avancar", response_model=RespostaRelogio)
def avancar(pedido: PedidoAvancarRelogio) -> RespostaRelogio:
    relogio.avancar(pedido.minutos)
    return _relogio()


@router.post("/relogio/repor", response_model=RespostaRelogio)
def repor() -> RespostaRelogio:
    relogio.repor()
    return _relogio()
