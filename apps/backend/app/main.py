"""Aplicacao FastAPI: cria a app, cria tabelas no arranque e expoe /health.

Um so processo uvicorn (1 worker). Sem Alembic: create_all + seed.
Os routers e as tarefas em segundo plano ligam-se aqui nas fases seguintes.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import definicoes
from app.database import criar_tabelas
from app.erros import registar_handlers
from app.routers import auth as rotas_auth
from app.routers import avaliacoes as rotas_avaliacoes
from app.routers import chegadas as rotas_chegadas
from app.routers import demo as rotas_demo
from app.routers import episodios as rotas_episodios
from app.routers import exames as rotas_exames
from app.routers import fila as rotas_fila
from app.routers import marcacoes as rotas_marcacoes
from app.routers import painel as rotas_painel
from app.routers import pre_triagem as rotas_pre_triagem
from app.routers import simulador as rotas_simulador
from app.routers import ussd as rotas_ussd
from app.routers import vistas as rotas_vistas
from app.routers import whatsapp as rotas_whatsapp
from app.routers import ws as rotas_ws
from app.services import tarefas


@asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    # create_all no arranque (idempotente). So se houver base de dados ligada.
    tarefa = None
    if definicoes.DATABASE_URL:
        criar_tabelas()
        if definicoes.DEMO_MODE:
            from app.seed import semear_tudo

            semear_tudo()
        # Faltas aos 15 min e limpeza de sessoes, a cada 30 s, sem bloquear.
        tarefa = tarefas.iniciar()
    yield
    if tarefa is not None:
        await tarefas.parar(tarefa)


def criar_app() -> FastAPI:
    app = FastAPI(title="Fila Zero no Hospital", lifespan=ciclo_de_vida)
    registar_handlers(app)
    app.include_router(rotas_auth.router)
    app.include_router(rotas_pre_triagem.router)
    app.include_router(rotas_marcacoes.router)
    app.include_router(rotas_chegadas.router)
    app.include_router(rotas_episodios.router)
    app.include_router(rotas_exames.router)
    app.include_router(rotas_fila.router)
    app.include_router(rotas_ws.router)
    app.include_router(rotas_avaliacoes.router)
    app.include_router(rotas_painel.router)
    app.include_router(rotas_vistas.router)
    app.include_router(rotas_demo.router)
    app.include_router(rotas_simulador.router)
    app.include_router(rotas_ussd.router)
    app.include_router(rotas_whatsapp.router)

    @app.get("/health")
    def health() -> dict:
        return {"estado": "ok"}

    return app


app = criar_app()
