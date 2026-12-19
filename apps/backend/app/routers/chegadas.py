"""POST /chegadas (balcao): confirma a chegada e poe o utente na fila.

A unidade e a do profissional do balcao (vem do token). Nunca se recusa
ninguem: sem marcacao e sem vaga, entra com `excedente = true`.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models
from app.auth import Sessao
from app.deps import exigir_papel, obter_db
from app.enums import MotivoAviso, Papel
from app.erros import NaoEncontrado
from app.schemas import PedidoChegada, RespostaChegada
from app.services import episodios, tempo_real

router = APIRouter(tags=["chegadas"])


def _resposta(ep: models.Episodio, novo: bool) -> RespostaChegada:
    return RespostaChegada(
        episodio_id=ep.id,
        senha=ep.senha,
        estado=ep.estado,
        circuito=ep.circuito,
        origem=ep.origem,
        excedente=ep.excedente,
        grupo_prioritario=ep.grupo_prioritario,
        hora_chegada=ep.hora_chegada,
        codigo_acesso=ep.codigo_acesso if novo else None,
    )


@router.post("/chegadas", response_model=RespostaChegada, status_code=201)
def registar_chegada(
    pedido: PedidoChegada,
    db: Session = Depends(obter_db),
    quem: Sessao = Depends(exigir_papel(Papel.balcao)),
) -> RespostaChegada:
    quem_fez = {"utilizador_id": quem.utilizador_id, "papel": quem.papel}
    escolhas = {"circuito": pedido.circuito, "grupo": pedido.grupo_prioritario}

    marcacao = None
    utente = None
    if pedido.modo == "senha":
        marcacao = episodios.marcacao_do_dia(db, quem.unidade_id, senha=pedido.senha)
        if marcacao is None:
            raise NaoEncontrado("nao ha marcacao de hoje com essa senha")
    elif pedido.modo == "documento":
        utente = episodios.procurar_utente_por_documento(db, pedido.numero_documento)
        if utente is None:
            raise NaoEncontrado("documento sem registo: use o registo manual")
        marcacao = episodios.marcacao_do_dia(db, quem.unidade_id, utente_id=utente.id)
    else:
        utente = episodios.obter_ou_criar_utente(db, **pedido.utente.model_dump())
        marcacao = episodios.marcacao_do_dia(db, quem.unidade_id, utente_id=utente.id)

    if marcacao is not None:
        ep = episodios.confirmar_chegada(db, marcacao, **escolhas, **quem_fez)
        novo = False
    else:
        ep = episodios.registar_espontaneo(
            db,
            utente=utente,
            unidade_id=quem.unidade_id,
            especialidade=pedido.especialidade,
            **escolhas,
            **quem_fez,
        )
        novo = True
    avisar = pedido.sinal_perigo and episodios.avisar_enfermeiro(
        db, ep, motivo=MotivoAviso.sinal_perigo, **quem_fez
    )
    db.commit()
    tempo_real.fila_actualizada(db, ep.unidade_id)
    if avisar:
        tempo_real.aviso_enfermeiro(ep, MotivoAviso.sinal_perigo)
    return _resposta(ep, novo)
