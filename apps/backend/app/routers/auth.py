"""POST /login: credenciais do profissional -> JWT de 8 h (publico)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import auth
from app.deps import obter_db
from app.schemas import PedidoLogin, ProfissionalResumo, RespostaLogin
from app.services.auditoria import auditar

router = APIRouter(tags=["auth"])


@router.post("/login", response_model=RespostaLogin)
def login(pedido: PedidoLogin, db: Session = Depends(obter_db)) -> RespostaLogin:
    prof = auth.autenticar(db, pedido.utilizador, pedido.palavra_passe)
    token, expira = auth.criar_token(prof)
    auditar(
        db,
        accao="login",
        entidade="profissional",
        entidade_id=prof.id,
        utilizador_id=prof.id,
        papel=prof.papel,
    )
    db.commit()
    return RespostaLogin(
        access_token=token,
        papel=prof.papel,
        unidade_id=prof.unidade_id,
        expira_em=expira,
        profissional=ProfissionalResumo(
            id=prof.id,
            nome=prof.nome,
            papel=prof.papel,
            unidade_id=prof.unidade_id,
            especialidade=prof.especialidade,
            consultorio=prof.consultorio,
            activo=prof.activo,
        ),
    )
