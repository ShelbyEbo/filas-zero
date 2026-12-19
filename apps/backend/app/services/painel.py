"""Painel da direccao (fase 10): indicadores de um dia numa unidade.

NOTA: ficheiro fora da arvore do guia. As regras do painel nao podem viver no
router (regra de ouro 4) e a arvore nao tinha servico para elas.

Indicadores (dia de Luanda):
- espera media ate a triagem (hora_chegada -> triagens.criada_em) e ate ao
  medico (hora_chegada -> hora_chamada);
- espera por sector: recepcao (chegada -> triagem), triagem (triagem ->
  chamada) e consultorio (chamada -> atendimentos.inicio);
- atendidos dentro do tempo-alvo por cor: laranja conta da triagem (alvo 10);
  amarelo, verde e azul contam ate a hora-limite do motor da fila; vermelho e
  imediato e so se conta;
- faltas, desistencias, concluidos, satisfacao da semana e pico por hora;
- alertas: consultorio parado (fila com gente e sem movimento ha 30 min) e o
  consultorio com a maior espera entre a chamada e o inicio;
- totais por motivo e municipio escondidos abaixo de 5 casos (seccao 5.7).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app import models
from app.config import regras_clinicas
from app.enums import Circuito, EstadoEpisodio, Origem, Prioridade
from app.services import episodios, motor_fila, prioridade_grupo, relogio

E = EstadoEpisodio

MINIMO_PARA_MOSTRAR = 5  # seccao 5.7: esconder totais abaixo de 5
CONSULTORIO_PARADO_MIN = 30


def semana_iso(dia: date) -> str:
    ano, semana, _ = dia.isocalendar()
    return f"{ano}-W{semana:02d}"  # o mesmo formato de episodios.semana_iso


def _minutos(inicio: datetime | None, fim: datetime | None) -> float | None:
    if inicio is None or fim is None:
        return None
    return (fim - inicio).total_seconds() / 60


def _media(valores) -> float | None:
    valores = [v for v in valores if v is not None]
    return round(sum(valores) / len(valores), 1) if valores else None


@dataclass
class _Linha:
    """Um episodio do dia com o que o painel precisa, ja junto."""

    ep: models.Episodio
    triagem: models.Triagem | None
    atendimento: models.Atendimento | None


def _carregar(db: Session, unidade_id: int, dia: date) -> list[_Linha]:
    inicio, fim = episodios.limites_dia_luanda(dia)
    referencia = func.coalesce(models.Episodio.hora_chegada, models.Episodio.hora_marcada)
    eps = db.execute(
        select(models.Episodio)
        .options(selectinload(models.Episodio.triagem))
        .where(
            models.Episodio.unidade_id == unidade_id,
            referencia >= inicio,
            referencia < fim,
        )
    ).scalars().all()
    atendimentos = {
        a.episodio_id: a
        for a in db.execute(
            select(models.Atendimento).where(
                models.Atendimento.episodio_id.in_([e.id for e in eps])
            )
        ).scalars()
    } if eps else {}
    return [_Linha(e, e.triagem, atendimentos.get(e.id)) for e in eps]


def _dentro_do_alvo(linhas: list[_Linha], regras: dict) -> dict:
    tempos = regras["tempos_alvo_min"]
    reducao = int(regras.get("reducao_grupo_min", 30))
    por_cor: dict[str, dict] = {p.value: {"chamados": 0, "dentro": 0} for p in Prioridade}

    for l in linhas:
        if l.triagem is None or l.ep.hora_chamada is None:
            continue
        cor = Prioridade(l.triagem.prioridade)
        conta = por_cor[cor.value]
        conta["chamados"] += 1
        if cor == Prioridade.vermelho:
            continue  # imediato: so se conta
        if cor == Prioridade.laranja:
            dentro = _minutos(l.triagem.criada_em, l.ep.hora_chamada) <= tempos["laranja"]
        else:
            item = motor_fila.construir_item(
                id=l.ep.id,
                prioridade=cor,
                origem=Origem(l.ep.origem),
                hora_chegada=l.ep.hora_chegada,
                hora_marcada=l.ep.hora_marcada,
                tempos_alvo=tempos,
                reducao_min=prioridade_grupo.reducao_minutos(l.ep.grupo_prioritario, reducao),
            )
            dentro = l.ep.hora_chamada <= item.hora_limite
        conta["dentro"] += int(dentro)

    for cor, conta in por_cor.items():
        avaliavel = cor != Prioridade.vermelho.value and conta["chamados"]
        conta["percentagem"] = round(100 * conta["dentro"] / conta["chamados"], 1) if avaliavel else None
        if cor == Prioridade.vermelho.value:
            conta["dentro"] = None
    return por_cor


def _alertas(linhas: list[_Linha], fila_com_gente: bool, agora: datetime) -> list[dict]:
    actividade: dict[str, datetime] = {}
    esperas: dict[str, list[float]] = defaultdict(list)
    for l in linhas:
        a = l.atendimento
        if a is None or not a.consultorio:
            continue
        marcos = [m for m in (l.ep.hora_chamada, a.inicio, a.fim) if m is not None]
        if marcos:
            actividade[a.consultorio] = max(actividade.get(a.consultorio, marcos[0]), *marcos)
        espera = _minutos(l.ep.hora_chamada, a.inicio)
        if espera is not None:
            esperas[a.consultorio].append(espera)

    alertas = []
    if fila_com_gente:
        for consultorio, ultima in sorted(actividade.items()):
            parado = _minutos(ultima, agora)
            if parado >= CONSULTORIO_PARADO_MIN:
                alertas.append(
                    {"tipo": "consultorio_parado", "consultorio": consultorio, "minutos": round(parado)}
                )
    medias = {c: sum(v) / len(v) for c, v in esperas.items() if v}
    if medias:
        pior = max(medias, key=lambda c: (medias[c], c))
        alertas.append(
            {"tipo": "maior_espera", "consultorio": pior, "minutos": round(medias[pior], 1)}
        )
    return alertas


def _por_motivo(linhas: list[_Linha], municipio: str) -> list[dict]:
    contagem = Counter(
        l.atendimento.motivo_confirmado
        for l in linhas
        if l.ep.estado == E.concluido.value and l.atendimento and l.atendimento.motivo_confirmado
    )
    return [
        {
            "motivo": motivo,
            "municipio": municipio,
            # Abaixo de 5 casos o total esconde-se (pode identificar pessoas).
            "total": total if total >= MINIMO_PARA_MOSTRAR else None,
            "oculto": total < MINIMO_PARA_MOSTRAR,
        }
        for motivo, total in sorted(contagem.items())
    ]


def indicadores(db: Session, unidade: models.Unidade, dia: date | None = None) -> dict:
    agora = relogio.agora()
    dia = dia or episodios.dia_luanda(agora)
    regras = regras_clinicas()
    linhas = _carregar(db, unidade.id, dia)

    chegaram = [l for l in linhas if l.ep.hora_chegada is not None]
    normal = [l for l in chegaram if l.ep.circuito == Circuito.normal.value]

    recepcao = [_minutos(l.ep.hora_chegada, l.triagem.criada_em if l.triagem else None) for l in normal]
    ate_medico = [_minutos(l.ep.hora_chegada, l.ep.hora_chamada) for l in chegaram]
    pos_triagem = [_minutos(l.triagem.criada_em if l.triagem else None, l.ep.hora_chamada) for l in normal]
    consultorio = [_minutos(l.ep.hora_chamada, l.atendimento.inicio if l.atendimento else None) for l in chegaram]

    picos = Counter(l.ep.hora_chegada.astimezone(episodios.FUSO_LUANDA).hour for l in chegaram)
    por_hora = {f"{h:02d}": n for h, n in sorted(picos.items())}
    hora_pico = max(por_hora, key=lambda h: (por_hora[h], h)) if por_hora else None

    notas = db.execute(
        select(func.avg(models.Avaliacao.nota), func.count(models.Avaliacao.id)).where(
            models.Avaliacao.unidade_id == unidade.id,
            models.Avaliacao.semana == semana_iso(dia),
        )
    ).one()

    estados = Counter(l.ep.estado for l in linhas)
    fila_com_gente = any(l.ep.estado in (E.presente.value, E.triado.value) for l in linhas)

    return {
        "unidade_id": unidade.id,
        "dia": dia.isoformat(),
        "semana": semana_iso(dia),
        "chegadas": len(chegaram),
        "concluidos": estados[E.concluido.value],
        "faltas": estados[E.faltou.value],
        "desistencias": estados[E.desistiu.value],
        "excedentes": sum(1 for l in chegaram if l.ep.excedente),
        "espera_media_triagem_min": _media(recepcao),
        "espera_media_medico_min": _media(ate_medico),
        "espera_por_sector_min": {
            "recepcao": _media(recepcao),
            "triagem": _media(pos_triagem),
            "consultorio": _media(consultorio),
        },
        "dentro_do_tempo_alvo": _dentro_do_alvo(linhas, regras),
        "satisfacao": {
            "media": round(float(notas[0]), 2) if notas[0] is not None else None,
            "avaliacoes": notas[1],
        },
        "chegadas_por_hora": por_hora,
        "hora_pico": hora_pico,
        "alertas": _alertas(linhas, fila_com_gente, agora),
        "por_motivo": _por_motivo(linhas, unidade.municipio),
    }


# --- Painel por municipio (fase 13, maquete para o Ministerio) ---------------------------


def por_municipio(db: Session, dia: date | None = None) -> dict:
    """Somas por municipio, sem nada que identifique pessoas.

    So totais e medias. Os motivos abaixo de 5 casos escondem-se, como no painel
    da unidade, mas aqui depois de somar as unidades do municipio.
    """
    dia = dia or episodios.dia_luanda(relogio.agora())
    grupos: dict[str, list[models.Unidade]] = defaultdict(list)
    for u in db.scalars(select(models.Unidade).order_by(models.Unidade.municipio, models.Unidade.id)):
        grupos[u.municipio].append(u)

    municipios = []
    for municipio, unidades in grupos.items():
        linhas = [l for u in unidades for l in _carregar(db, u.id, dia)]
        chegaram = [l for l in linhas if l.ep.hora_chegada is not None]
        estados = Counter(l.ep.estado for l in linhas)
        ate_medico = [_minutos(l.ep.hora_chegada, l.ep.hora_chamada) for l in chegaram]
        alvo = _dentro_do_alvo(linhas, regras_clinicas())
        chamados = sum(c["chamados"] for cor, c in alvo.items() if cor != Prioridade.vermelho.value)
        dentro = sum(c["dentro"] or 0 for cor, c in alvo.items() if cor != Prioridade.vermelho.value)
        municipios.append(
            {
                "municipio": municipio,
                "unidades": [{"id": u.id, "nome": u.nome, "nivel": u.nivel} for u in unidades],
                "chegadas": len(chegaram),
                "concluidos": estados[E.concluido.value],
                "desistencias": estados[E.desistiu.value],
                "faltas": estados[E.faltou.value],
                "espera_media_medico_min": _media(ate_medico),
                "dentro_do_tempo_alvo_pct": round(100 * dentro / chamados, 1) if chamados else None,
                "por_motivo": _por_motivo(linhas, municipio),
            }
        )
    return {"dia": dia.isoformat(), "semana": semana_iso(dia), "municipios": municipios}
