"""Excecoes de dominio e o seu mapeamento para HTTP.

Os servicos levantam estas excecoes; os routers (e um handler global)
traduzem-nas para respostas HTTP. Assim a regra fica nos servicos e os
routers so orquestram.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class ErroDominio(Exception):
    """Base de todas as excecoes de dominio."""

    estado_http: int = 400
    codigo: str = "erro_dominio"

    def __init__(self, mensagem: str = "", detalhe: dict | None = None):
        super().__init__(mensagem or self.codigo)
        self.mensagem = mensagem or self.codigo
        self.detalhe = detalhe or {}


class NaoEncontrado(ErroDominio):
    estado_http = 404
    codigo = "nao_encontrado"


class ConflitoVaga(ErroDominio):
    """A vaga ja nao esta livre. detalhe traz alternativas livres."""

    estado_http = 409
    codigo = "conflito_vaga"


class TransicaoInvalida(ErroDominio):
    """Transicao de estado de episodio nao permitida (seccao 5.5)."""

    estado_http = 409
    codigo = "transicao_invalida"


class RegraNegocio(ErroDominio):
    """Violacao de uma regra de negocio generica."""

    estado_http = 400
    codigo = "regra_negocio"


class NaoAutorizado(ErroDominio):
    estado_http = 401
    codigo = "nao_autorizado"


class PapelProibido(ErroDominio):
    estado_http = 403
    codigo = "papel_proibido"


def registar_handlers(app: FastAPI) -> None:
    """Liga um handler que traduz ErroDominio para JSON com o estado certo."""

    @app.exception_handler(ErroDominio)
    async def _handler(_: Request, exc: ErroDominio) -> JSONResponse:
        corpo = {"erro": exc.codigo, "mensagem": exc.mensagem}
        if exc.detalhe:
            corpo["detalhe"] = exc.detalhe
        return JSONResponse(status_code=exc.estado_http, content=corpo)
