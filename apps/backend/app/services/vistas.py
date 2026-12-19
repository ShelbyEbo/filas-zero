"""Vistas de leitura para os ecras (frontend): o dia da unidade, a ficha de um
episodio, a sala, os pedidos de exame, as unidades e a equipa.

So le: nenhuma funcao daqui muda estados (isso e sempre services/episodios.py).
Nomes e idades so vao para as vistas do hospital; a sala recebe senha e consultorio.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app import models
from app.config import PASTA_CONFIG, regras_clinicas
from app.enums import Circuito, EstadoExame, Papel
from app.enums import EstadoEpisodio as E
from app.erros import NaoEncontrado
from app.services import episodios, perfis, relogio

# Ate onde mostra o ecra da sala.
SALA_ANTERIORES = 4
SALA_A_SEGUIR = 4


# --- Exames -------------------------------------------------------------------------------


def tipos_exame() -> list[dict]:
    """Exames do «Da Tempo» (regras_clinicas.yaml), com o nome para os ecras."""
    return [
        {
            "tipo": tipo,
            "nome": str(regra.get("nome") or tipo.replace("_", " ").capitalize()),
            "duracao_min": int(regra["duracao_min"]),
            "margem_min": int(regra["margem_min"]),
        }
        for tipo, regra in (regras_clinicas().get("exames") or {}).items()
    ]


def _info_exame(tipo: str) -> dict:
    for t in tipos_exame():
        if t["tipo"] == tipo:
            return t
    return {"tipo": tipo, "nome": tipo.replace("_", " ").capitalize(), "duracao_min": 0, "margem_min": 0}


def exame(ex: models.Exame, hora_estimada: datetime | None, nomes: dict[int, str]) -> dict:
    """O exame com as horas que os ecras precisam (autorizar ate, resultado previsto)."""
    info = _info_exame(ex.tipo)
    autorizar_ate = (
        hora_estimada - timedelta(minutes=info["duracao_min"] + info["margem_min"])
        if hora_estimada and ex.estado == EstadoExame.pedido.value
        else None
    )
    previsto = (
        ex.decidido_em + timedelta(minutes=info["duracao_min"])
        if ex.decidido_em and ex.estado == EstadoExame.em_curso.value
        else None
    )
    return {
        "id": ex.id,
        "episodio_id": ex.episodio_id,
        "tipo": ex.tipo,
        "nome": info["nome"],
        "duracao_min": info["duracao_min"],
        "estado": ex.estado,
        "sugerido_pelo_sistema": ex.sugerido_pelo_sistema,
        "pedido_por_nome": nomes.get(ex.pedido_por) if ex.pedido_por else None,
        "pedido_em": ex.pedido_em,
        "decidido_por_nome": nomes.get(ex.decidido_por) if ex.decidido_por else None,
        "decidido_em": ex.decidido_em,
        "autorizar_ate": autorizar_ate,
        "resultado": ex.resultado,
        "resultado_em": ex.resultado_em,
        "resultado_previsto": previsto,
    }


# --- O dia da unidade ------------------------------------------------------------------------


def _episodios_do_dia(db: Session, unidade_id: int) -> list[models.Episodio]:
    """Os episodios de hoje (Luanda): marcados para hoje, chegados hoje ou ainda activos."""
    inicio, fim = episodios.limites_dia_luanda(episodios.dia_luanda(relogio.agora()))
    quando = func.coalesce(
        models.Episodio.hora_marcada, models.Episodio.hora_chegada, models.Episodio.criada_em
    )
    activos = [E.presente.value, E.triado.value, E.chamado.value, E.em_atendimento.value]
    return list(
        db.execute(
            select(models.Episodio)
            .options(selectinload(models.Episodio.triagem), selectinload(models.Episodio.utente))
            .where(
                models.Episodio.unidade_id == unidade_id,
                models.Episodio.estado != E.cancelado.value,
                or_(and_(quando >= inicio, quando < fim), models.Episodio.estado.in_(activos)),
            )
            .order_by(models.Episodio.id)
        ).scalars()
    )


def _nomes_profissionais(db: Session, unidade_id: int) -> dict[int, str]:
    return dict(
        db.execute(
            select(models.Profissional.id, models.Profissional.nome).where(
                models.Profissional.unidade_id == unidade_id
            )
        ).all()
    )


def _por_episodio(db: Session, modelo, ids: list[int]) -> dict:
    if not ids:
        return {}
    linhas = db.execute(
        select(modelo).where(modelo.episodio_id.in_(ids)).order_by(modelo.id)
    ).scalars()
    resultado: dict = {}
    for linha in linhas:
        resultado.setdefault(linha.episodio_id, []).append(linha)
    return resultado


def _linha(
    ep: models.Episodio,
    lugar: episodios.LugarNaFila | None,
    atendimento: models.Atendimento | None,
    exames: list[models.Exame],
    nomes: dict[int, str],
    agora: datetime,
) -> dict:
    hoje = episodios.dia_luanda(agora)
    t = ep.triagem
    inicio_espera = lugar.item.inicio_espera if lugar else None
    a_esperar = E(ep.estado) in (E.presente, E.triado)
    desde = inicio_espera or ep.hora_chegada
    return {
        "id": ep.id,
        "senha": ep.senha,
        "nome": ep.utente.nome,
        "idade": episodios.idade_em(ep.utente.data_nascimento, hoje),
        "estado": ep.estado,
        "circuito": ep.circuito,
        "origem": ep.origem,
        "grupo_prioritario": ep.grupo_prioritario,
        "excedente": ep.excedente,
        "prioridade": t.prioridade if t else None,
        "hora_marcada": ep.hora_marcada,
        "hora_chegada": ep.hora_chegada,
        "triado_em": t.criada_em if t else None,
        "espera_min": (
            max(0, round((agora - desde).total_seconds() / 60)) if a_esperar and desde else None
        ),
        "hora_limite": lugar.item.hora_limite if lugar else None,
        "hora_estimada": lugar.hora_estimada if lugar else None,
        "minutos_estimados": lugar.minutos_estimados if lugar else None,
        "posicao": lugar.posicao if lugar else None,
        "exame": exame(exames[-1], lugar.hora_estimada if lugar else None, nomes) if exames else None,
        "medico_id": atendimento.medico_id if atendimento else None,
        "medico_nome": nomes.get(atendimento.medico_id) if atendimento else None,
        "consultorio": atendimento.consultorio if atendimento else None,
        "chamado_em": ep.hora_chamada,
        "inicio_consulta": atendimento.inicio if atendimento else None,
        "atendido_em": atendimento.fim if atendimento else None,
        "aviso": ep.aviso,
        "aviso_em": ep.aviso_em,
    }


def unidade(db: Session, unidade_id: int) -> dict:
    u = db.get(models.Unidade, unidade_id)
    if u is None:
        raise NaoEncontrado("unidade nao encontrada", {"unidade_id": unidade_id})
    especialidades = db.execute(
        select(models.Servico.especialidade)
        .where(models.Servico.unidade_id == u.id, models.Servico.circuito == Circuito.normal.value)
        .order_by(models.Servico.id)
    ).scalars().all()
    consultorios = db.execute(
        select(models.Profissional.consultorio)
        .where(
            models.Profissional.unidade_id == u.id,
            models.Profissional.papel == Papel.medico.value,
            models.Profissional.consultorio.is_not(None),
        )
        .distinct()
        .order_by(models.Profissional.consultorio)
    ).scalars().all()
    return {
        "id": u.id,
        "nome": u.nome,
        "municipio": u.municipio,
        "nivel": u.nivel,
        "nivel_nome": perfis.nome_do_nivel(u.nivel),
        "modulos": perfis.modulos(u),
        "urgencia_24h": u.nivel >= 3,
        "especialidades": list(especialidades),
        "consultorios": list(consultorios),
    }


def unidades(db: Session) -> list[dict]:
    ids = db.execute(select(models.Unidade.id).order_by(models.Unidade.id)).scalars().all()
    return [unidade(db, i) for i in ids]


def dia(db: Session, unidade_id: int) -> dict:
    """Todos os episodios de hoje, cada um com o lugar na fila, o medico e o ultimo exame."""
    agora = relogio.agora()
    fila = episodios.fila_da_unidade(db, unidade_id)
    eps = _episodios_do_dia(db, unidade_id)
    ids = [e.id for e in eps]
    atendimentos = {k: v[-1] for k, v in _por_episodio(db, models.Atendimento, ids).items()}
    exames = _por_episodio(db, models.Exame, ids)
    nomes = _nomes_profissionais(db, unidade_id)
    return {
        "unidade": unidade(db, unidade_id),
        "agora": agora,
        "medicos_activos": episodios.medicos_activos(db, unidade_id),
        "episodios": [
            _linha(
                e,
                episodios.lugar_de(fila, e.id),
                atendimentos.get(e.id),
                exames.get(e.id, []),
                nomes,
                agora,
            )
            for e in eps
        ],
    }


def detalhe(db: Session, episodio_id: int, unidade_id: int) -> dict:
    """A ficha de um episodio para o hospital: linha do dia, triagem e todos os exames."""
    ep = db.execute(
        select(models.Episodio)
        .options(selectinload(models.Episodio.triagem), selectinload(models.Episodio.utente))
        .where(models.Episodio.id == episodio_id, models.Episodio.unidade_id == unidade_id)
    ).scalar_one_or_none()
    if ep is None:
        raise NaoEncontrado("episodio nao encontrado", {"episodio_id": episodio_id})
    agora = relogio.agora()
    lugar = episodios.lugar_de(episodios.fila_da_unidade(db, unidade_id), ep.id)
    atendimento = _por_episodio(db, models.Atendimento, [ep.id]).get(ep.id, [None])[-1]
    exames = _por_episodio(db, models.Exame, [ep.id]).get(ep.id, [])
    nomes = _nomes_profissionais(db, unidade_id)
    linha = _linha(ep, lugar, atendimento, exames, nomes, agora)
    t = ep.triagem
    linha["triagem"] = (
        {
            "prioridade": t.prioridade,
            "sinais_perigo": t.sinais_perigo or [],
            "temperatura": t.temperatura,
            "oxigenio": t.oxigenio,
            "pulso": t.pulso,
            "peso": t.peso,
            "enfermeiro_nome": nomes.get(t.enfermeiro_id),
            "criada_em": t.criada_em,
        }
        if t
        else None
    )
    hora = lugar.hora_estimada if lugar else None
    linha["exames"] = [exame(x, hora, nomes) for x in exames]
    linha["tipo_documento"] = ep.utente.tipo_documento
    linha["data_nascimento"] = ep.utente.data_nascimento
    return linha


def procurar_chegada(db: Session, unidade_id: int, termo: str) -> list[dict]:
    """Balcao: episodios de hoje pela senha (A012) ou pelo numero do documento (hash)."""
    termo = termo.strip()
    eps = _episodios_do_dia(db, unidade_id)
    por_senha = [e for e in eps if e.senha.upper() == termo.upper()]
    if por_senha:
        encontrados = por_senha
    else:
        utente = episodios.procurar_utente_por_documento(db, termo)
        encontrados = [e for e in eps if utente is not None and e.utente_id == utente.id]
    return [detalhe(db, e.id, unidade_id) for e in encontrados]


# --- Sala e pedidos de exame ---------------------------------------------------------------


def sala(db: Session, unidade_id: int) -> dict:
    """Ecra da sala: so senha, consultorio e hora da chamada; nunca o nome."""
    agora = relogio.agora()
    inicio, fim = episodios.limites_dia_luanda(episodios.dia_luanda(agora))
    chamados = db.execute(
        select(models.Episodio.senha, models.Atendimento.consultorio, models.Episodio.hora_chamada)
        .join(models.Atendimento, models.Atendimento.episodio_id == models.Episodio.id)
        .where(
            models.Episodio.unidade_id == unidade_id,
            models.Episodio.hora_chamada >= inicio,
            models.Episodio.hora_chamada < fim,
        )
        .order_by(models.Episodio.hora_chamada.desc())
        .limit(SALA_ANTERIORES + 1)
    ).all()
    chamadas = [
        {"senha": s, "consultorio": c or "", "chamado_em": h} for s, c, h in chamados
    ]
    fila = episodios.fila_da_unidade(db, unidade_id)
    return {
        "agora": agora,
        "actual": chamadas[0] if chamadas else None,
        "anteriores": chamadas[1:],
        "a_seguir": [l.episodio.senha for l in (*fila.normal, *fila.rapido)][:SALA_A_SEGUIR],
    }


def pedidos_exame(db: Session, unidade_id: int) -> list[dict]:
    """Os exames de hoje, com o utente a que pertencem (para o medico decidir)."""
    vista = dia(db, unidade_id)
    por_id = {e["id"]: e for e in vista["episodios"]}
    exames = _por_episodio(db, models.Exame, list(por_id))
    nomes = _nomes_profissionais(db, unidade_id)
    resultado = []
    for episodio_id, lista in exames.items():
        e = por_id[episodio_id]
        for x in lista:
            resultado.append(
                {
                    **exame(x, e["hora_estimada"], nomes),
                    "senha": e["senha"],
                    "nome_utente": e["nome"],
                    "idade": e["idade"],
                    "prioridade": e["prioridade"],
                    "hora_estimada": e["hora_estimada"],
                }
            )
    return resultado


# --- Equipa ---------------------------------------------------------------------------------


def profissionais(db: Session, unidade_id: int) -> list[dict]:
    lista = db.execute(
        select(models.Profissional)
        .where(models.Profissional.unidade_id == unidade_id)
        .order_by(models.Profissional.papel, models.Profissional.nome)
    ).scalars()
    return [
        {
            "id": p.id,
            "unidade_id": p.unidade_id,
            "nome": p.nome,
            "papel": p.papel,
            "especialidade": p.especialidade,
            "consultorio": p.consultorio,
            "activo": p.activo,
        }
        for p in lista
    ]


def motivos() -> list[dict]:
    """Motivos de conclusao (config/motivos.json): o medico escolhe um ao concluir."""
    with open(PASTA_CONFIG / "motivos.json", encoding="utf-8") as f:
        return [{"codigo": m["codigo"], "nome": m["descricao"]} for m in json.load(f)["motivos"]]



def tipos_nome(tipo: str) -> str:
    return _info_exame(tipo)["nome"]


def destinos() -> list[dict]:
    """Destinos no fim da consulta (config/destinos.json)."""
    with open(PASTA_CONFIG / "destinos.json", encoding="utf-8") as f:
        return [{"codigo": d["codigo"], "nome": d["descricao"]} for d in json.load(f)["destinos"]]
