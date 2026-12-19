"""Dados ficticios de base (seccao 7, fase 2).

So dados ficticios. Idempotente: pode correr varias vezes sem duplicar
(get-or-create por chave natural). Conta esperada de linhas em CONTAGENS.

Palavras-passe de seed: todas "demo1234" (documentadas no README).
"""

from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta, timezone

import bcrypt
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.config import definicoes
from app.database import sessao as _sessao_dep
from app.enums import (
    Canal,
    Circuito,
    EstadoEpisodio,
    EstadoVaga,
    Origem,
    Papel,
    Prioridade,
    TipoDocumento,
    TipoVaga,
)
from app import crypto, models
from app.services import episodios as _episodios
from app.services import relogio

SENHA_SEED = "demo1234"

# Contagem esperada por tabela depois de semear (para o teste da fase 2).
CONTAGENS = {
    "unidades": 3,
    "profissionais": 10,
    "servicos": 7,
    "utentes": 30,
    "vagas": 40,
}

_VAGAS_POR_HORA = 10
_HORAS_VAGAS = (8, 9, 10, 11)  # 4 horas -> 40 vagas


def _hash(senha: str) -> str:
    return bcrypt.hashpw(senha.encode(), bcrypt.gensalt()).decode()


def _get_or_create(db: Session, modelo, filtros: dict, valores: dict):
    """Devolve a linha existente que bate os filtros, ou cria uma nova."""
    stmt = select(modelo)
    for coluna, valor in filtros.items():
        stmt = stmt.where(getattr(modelo, coluna) == valor)
    existente = db.execute(stmt).scalars().first()
    if existente is not None:
        return existente, False
    obj = modelo(**valores)
    db.add(obj)
    db.flush()
    return obj, True


def _semear_unidades(db: Session) -> dict[int, models.Unidade]:
    dados = [
        ("Posto de Saude Rangel", "Luanda", 1),
        ("Centro de Saude Maianga", "Luanda", 2),
        ("Hospital Geral de Luanda", "Luanda", 3),
    ]
    unidades = {}
    for nome, municipio, nivel in dados:
        u, _ = _get_or_create(
            db,
            models.Unidade,
            {"nome": nome, "municipio": municipio},
            {
                "nome": nome,
                "municipio": municipio,
                "nivel": nivel,
                "quota_marcacao": 0.60,
                "tolerancia_falta_min": 15,
                "modulos": {},
            },
        )
        unidades[nivel] = u
    return unidades


def _semear_profissionais(db: Session, unidades: dict[int, models.Unidade]) -> None:
    nivel2 = unidades[2]
    nivel3 = unidades[3]

    # 6 medicos (3 em cada uma das unidades maiores).
    medicos = [
        ("Dra. Ana Neto", "medico1", nivel2, "clinica_geral", "C1"),
        ("Dr. Jose Dias", "medico2", nivel2, "pediatria", "C2"),
        ("Dra. Rosa Lima", "medico3", nivel2, "clinica_geral", "C3"),
        ("Dr. Paulo Mota", "medico4", nivel3, "clinica_geral", "C1"),
        ("Dra. Sofia Vaz", "medico5", nivel3, "ginecologia", "C2"),
        ("Dr. Mario Sao", "medico6", nivel3, "clinica_geral", "C3"),
    ]
    for nome, utilizador, unidade, esp, consultorio in medicos:
        _get_or_create(
            db,
            models.Profissional,
            {"utilizador": utilizador},
            {
                "unidade_id": unidade.id,
                "nome": nome,
                "utilizador": utilizador,
                "palavra_passe_hash": _hash(SENHA_SEED),
                "papel": Papel.medico.value,
                "especialidade": esp,
                "consultorio": consultorio,
                "activo": True,
            },
        )

    # Um utilizador por cada outro papel.
    outros = [
        ("Balcao Maianga", "balcao1", Papel.balcao),
        ("Enfermeiro Carlos", "enfermeiro1", Papel.enfermeiro),
        ("Direccao Maianga", "direccao1", Papel.direccao),
        ("Farmacia Maianga", "farmacia1", Papel.farmacia),
    ]
    for nome, utilizador, papel in outros:
        _get_or_create(
            db,
            models.Profissional,
            {"utilizador": utilizador},
            {
                "unidade_id": nivel2.id,
                "nome": nome,
                "utilizador": utilizador,
                "palavra_passe_hash": _hash(SENHA_SEED),
                "papel": papel.value,
                "especialidade": None,
                "consultorio": None,
                "activo": True,
            },
        )


def _semear_servicos(db: Session, unidades: dict[int, models.Unidade]) -> None:
    especs = {
        1: [("clinica_geral", Circuito.normal)],
        2: [
            ("clinica_geral", Circuito.normal),
            ("pediatria", Circuito.normal),
            ("rapido", Circuito.rapido),
        ],
        3: [
            ("clinica_geral", Circuito.normal),
            ("ginecologia", Circuito.normal),
            ("rapido", Circuito.rapido),
        ],
    }
    for nivel, lista in especs.items():
        unidade = unidades[nivel]
        for esp, circuito in lista:
            _get_or_create(
                db,
                models.Servico,
                {"unidade_id": unidade.id, "especialidade": esp},
                {
                    "unidade_id": unidade.id,
                    "especialidade": esp,
                    "circuito": circuito.value,
                    "documentos_necessarios": [],
                    "duracao_media_min": 12,
                },
            )


def _semear_utentes(db: Session) -> None:
    hoje = relogio.agora().date()
    for i in range(1, 31):
        # Idades variadas: alguns idosos (>=60) para testar grupo prioritario.
        idade = 20 + (i * 3) % 70
        nascimento = date(hoje.year - idade, 1 + (i % 12), 1 + (i % 27))
        telefone = f"9{i:08d}"
        documento = f"00{i:06d}LA{i:03d}"
        doc_hash = crypto.hash_pesquisa(documento)
        _get_or_create(
            db,
            models.Utente,
            {"numero_documento_hash": doc_hash},
            {
                "nome": f"Utente Ficticio {i:02d}",
                "data_nascimento": nascimento,
                "telefone_cifrado": crypto.cifrar(telefone),
                "telefone_hash": crypto.hash_pesquisa(telefone),
                "tipo_documento": TipoDocumento.bi.value,
                "numero_documento_cifrado": crypto.cifrar(documento),
                "numero_documento_hash": doc_hash,
            },
        )


def _semear_vagas(db: Session, unidades: dict[int, models.Unidade]) -> None:
    unidade = unidades[2]
    especialidade = "clinica_geral"

    # Idempotente: se ja houver vagas desta unidade, nao gera de novo.
    ja_tem = db.execute(
        select(func.count())
        .select_from(models.Vaga)
        .where(models.Vaga.unidade_id == unidade.id)
    ).scalar_one()
    if ja_tem:
        return

    # O dia de Luanda, como os cenarios: entre as 23:00 e as 24:00 UTC ja e o dia
    # seguinte em Luanda, e as vagas ficavam no dia errado (sem vagas para marcar).
    hoje = _episodios.dia_luanda(relogio.agora())
    n_marcacao = round(_VAGAS_POR_HORA * float(unidade.quota_marcacao))  # 6
    for hora in _HORAS_VAGAS:
        inicio = datetime.combine(hoje, time(hora, 0), tzinfo=timezone.utc)
        for n in range(_VAGAS_POR_HORA):
            tipo = TipoVaga.marcacao if n < n_marcacao else TipoVaga.espontanea
            db.add(
                models.Vaga(
                    unidade_id=unidade.id,
                    especialidade=especialidade,
                    inicio=inicio,
                    tipo=tipo.value,
                    estado=EstadoVaga.livre.value,
                )
            )
    db.flush()


# --- Historico (para a previsao e o painel de ontem) ----------------------------------
#
# Movimento ficticio das ultimas semanas no Centro de Saude Maianga: chegadas por
# hora com o pico da manha, triagem, chamada e consulta. Deterministico (a mesma
# semente por dia), para a demonstracao dar sempre os mesmos numeros.

# Chegadas medias por dia da semana (segunda a domingo).
_CHEGADAS_DIA = (34, 30, 30, 28, 32, 16, 8)
# Peso de cada hora de Luanda nas chegadas.
_PESO_HORA = {7: 14, 8: 22, 9: 18, 10: 14, 11: 10, 12: 7, 13: 6, 14: 5, 15: 4}
_PESO_COR = {
    Prioridade.vermelho: 2,
    Prioridade.laranja: 8,
    Prioridade.amarelo: 25,
    Prioridade.verde: 45,
    Prioridade.azul: 20,
}
# Espera depois da triagem, em minutos (minimo, maximo), por cor.
_ESPERA_COR = {
    Prioridade.vermelho: (0, 2),
    Prioridade.laranja: (3, 12),
    Prioridade.amarelo: (15, 60),
    Prioridade.verde: (30, 110),
    Prioridade.azul: (40, 150),
}


# O historico distingue-se pelo codigo de acesso: "h" minusculo e 9 caracteres
# (os reais sao 8 maiusculas). O reiniciar da demonstracao nao lhe toca.
_E_HISTORICO = models.Episodio.codigo_acesso.like("h%")


def _apagar_historico(db: Session) -> None:
    ids = select(models.Episodio.id).where(_E_HISTORICO)
    db.execute(delete(models.Atendimento).where(models.Atendimento.episodio_id.in_(ids)))
    db.execute(delete(models.Triagem).where(models.Triagem.episodio_id.in_(ids)))
    db.execute(delete(models.Episodio).where(_E_HISTORICO))


def _semear_historico(db: Session, unidades: dict[int, models.Unidade]) -> int:
    """Cria SEED_HISTORICO_SEMANAS de movimento passado. Devolve quantos episodios.

    Se ja houver historico ate ontem, com as semanas certas, nao faz nada. Se estiver
    desactualizado (outro dia, outras semanas) ou desligado (0), apaga-o primeiro.
    So toca no historico: o movimento de hoje fica.
    """
    semanas = definicoes.SEED_HISTORICO_SEMANAS
    unidade = unidades[2]
    hoje = _episodios.dia_luanda(relogio.agora())
    primeiro, ultimo, total = db.execute(
        select(
            func.min(models.Episodio.hora_chegada),
            func.max(models.Episodio.hora_chegada),
            func.count(models.Episodio.id),
        ).where(_E_HISTORICO)
    ).one()
    if total and semanas > 0:
        dias = (_episodios.dia_luanda(primeiro), _episodios.dia_luanda(ultimo))
        if dias == (hoje - timedelta(weeks=semanas), hoje - timedelta(days=1)):
            return 0
    if total:
        _apagar_historico(db)
    if semanas <= 0:
        return 0

    utentes = db.execute(
        select(models.Utente.id)
        .where(models.Utente.numero_documento_hash.in_(_documentos_seed()))
        .order_by(models.Utente.id)
    ).scalars().all()
    equipa = db.execute(
        select(models.Profissional).where(models.Profissional.unidade_id == unidade.id)
    ).scalars().all()
    medicos = [p.id for p in equipa if p.papel == Papel.medico.value]
    enfermeiros = [p.id for p in equipa if p.papel == Papel.enfermeiro.value]
    servico = db.execute(
        select(models.Servico.id).where(
            models.Servico.unidade_id == unidade.id,
            models.Servico.especialidade == ESPECIALIDADE_DEMO,
        )
    ).scalar_one_or_none()
    if not (utentes and medicos and enfermeiros):
        return 0
    motivos = sorted(_episodios.motivos_validos())

    episodios: list[dict] = []
    depois: list[tuple[dict, dict]] = []
    for dias_atras in range(semanas * 7, 0, -1):
        dia = hoje - timedelta(days=dias_atras)
        rng = random.Random(f"historico-{unidade.id}-{dia.isoformat()}")
        n = max(0, _CHEGADAS_DIA[dia.weekday()] + rng.randint(-3, 3))
        horas = rng.choices(list(_PESO_HORA), weights=list(_PESO_HORA.values()), k=n)
        chegadas = sorted(_luanda(dia, h, rng.randrange(60)) for h in horas)
        for i, chegada in enumerate(chegadas, start=1):
            marcado = rng.random() < 0.5
            cor = rng.choices(list(_PESO_COR), weights=list(_PESO_COR.values()))[0]
            triada = chegada + timedelta(minutes=rng.randint(4, 25))
            desistiu = cor in (Prioridade.verde, Prioridade.azul) and rng.random() < 0.08
            chamada = None if desistiu else triada + timedelta(minutes=rng.randint(*_ESPERA_COR[cor]))
            ep = dict(
                utente_id=rng.choice(utentes),
                unidade_id=unidade.id,
                servico_id=servico,
                senha=f"A{i:03d}",
                codigo_acesso=_codigo(rng),
                canal=rng.choice((Canal.web, Canal.ussd, Canal.whatsapp)).value if marcado else Canal.balcao.value,
                circuito=Circuito.normal.value,
                origem=(Origem.marcado if marcado else Origem.espontaneo).value,
                estado=(EstadoEpisodio.desistiu if desistiu else EstadoEpisodio.concluido).value,
                hora_marcada=chegada.replace(minute=0) if marcado else None,
                hora_chegada=chegada,
                hora_chamada=chamada,
                criada_em=chegada - timedelta(days=1) if marcado else chegada,
                excedente=False,
                avaliacao_pedida=False,
            )
            episodios.append(ep)
            depois.append((ep, {"cor": cor, "triada": triada, "chamada": chamada, "rng": rng}))

    # INSERT em lote sem RETURNING (o ORM com RETURNING levava segundos); os ids
    # leem-se depois pelo codigo de acesso, que e unico.
    _inserir(db, models.Episodio, episodios)
    ids = dict(
        db.execute(
            select(models.Episodio.codigo_acesso, models.Episodio.id).where(
                models.Episodio.unidade_id == unidade.id,
                models.Episodio.codigo_acesso.like("h%"),
            )
        ).all()
    )

    triagens, atendimentos = [], []
    for ep, d in depois:
        rng = d["rng"]
        episodio_id = ids[ep["codigo_acesso"]]
        triagens.append(
            dict(
                episodio_id=episodio_id,
                prioridade=d["cor"].value,
                enfermeiro_id=rng.choice(enfermeiros),
                criada_em=d["triada"],
            )
        )
        if d["chamada"] is not None:
            inicio = d["chamada"] + timedelta(minutes=rng.randint(1, 4))
            atendimentos.append(
                dict(
                    episodio_id=episodio_id,
                    medico_id=rng.choice(medicos),
                    inicio=inicio,
                    fim=inicio + timedelta(minutes=rng.randint(8, 20)),
                    motivo_confirmado=rng.choice(motivos),
                )
            )
    _inserir(db, models.Triagem, triagens)
    _inserir(db, models.Atendimento, atendimentos)
    return len(episodios)


def _inserir(db: Session, modelo, linhas: list[dict]) -> None:
    """COPY do psycopg: milhares de linhas numa so ida, sem compilar SQL por linha."""
    if not linhas:
        return
    colunas = list(linhas[0])
    cursor = db.connection().connection.driver_connection.cursor()
    tabela = modelo.__table__.name
    with cursor.copy(f"COPY {tabela} ({', '.join(colunas)}) FROM STDIN") as copia:
        for linha in linhas:
            copia.write_row([linha[c] for c in colunas])


_ALFABETO_HISTORICO = "abcdefghjkmnpqrstuvwxyz23456789"


def _codigo(rng: random.Random) -> str:
    """Codigo de acesso do historico: comeca por "h" (os reais nunca tem 9 letras)."""
    return "h" + "".join(rng.choice(_ALFABETO_HISTORICO) for _ in range(8))


def semear(db: Session) -> None:
    """Semeia todos os dados de base nesta sessao (sem fazer commit)."""
    unidades = _semear_unidades(db)
    _semear_profissionais(db, unidades)
    _semear_servicos(db, unidades)
    _semear_utentes(db)
    _semear_vagas(db, unidades)
    _semear_historico(db, unidades)


def semear_tudo() -> dict[str, int]:
    """Abre uma sessao, semeia, faz commit e devolve as contagens por tabela."""
    gen = _sessao_dep()
    db = next(gen)
    try:
        semear(db)
        db.commit()
        return contar(db)
    finally:
        gen.close()


def contar(db: Session) -> dict[str, int]:
    tabelas = {
        "unidades": models.Unidade,
        "profissionais": models.Profissional,
        "servicos": models.Servico,
        "utentes": models.Utente,
        "vagas": models.Vaga,
    }
    return {
        nome: db.execute(select(func.count()).select_from(m)).scalar_one()
        for nome, m in tabelas.items()
    }


# =============================================================================
# Demonstracao (fase 11): reiniciar e cenarios
# =============================================================================
#
# Os cenarios usam os servicos reais (chegada, triagem, motor da fila), com o
# relogio fixado nas horas do exemplo. Cada cenario comeca por reiniciar, por
# isso correr o mesmo cenario varias vezes da sempre o mesmo resultado.
# As horas do guia sao de Luanda (UTC+1).

# Tabelas de movimento, pela ordem das chaves estrangeiras.
_MOVIMENTO = (
    models.Notificacao,
    models.Exame,
    models.Atendimento,
    models.Triagem,
    models.Episodio,
    models.Avaliacao,
    models.Auditoria,
    models.SessaoCanal,
)

ESPECIALIDADE_DEMO = "clinica_geral"

# Seccao 5.1: (nome, hora de chegada em Luanda, cor).
NOVE_HORAS = (
    ("Maria", (7, 10), Prioridade.verde),
    ("Joao", (8, 20), Prioridade.amarelo),
    ("Pedro", (8, 30), Prioridade.azul),
    ("Ana", (8, 58), Prioridade.laranja),
    ("Rosa", (8, 59), Prioridade.vermelho),
)


def _luanda(dia: date, h: int, m: int) -> datetime:
    return datetime.combine(dia, time(h, m), tzinfo=_episodios.FUSO_LUANDA).astimezone(timezone.utc)


def _hhmm(instante: datetime | None) -> str | None:
    return instante.astimezone(_episodios.FUSO_LUANDA).strftime("%H:%M") if instante else None


def _documentos_seed() -> set[str]:
    return {crypto.hash_pesquisa(f"00{i:06d}LA{i:03d}") for i in range(1, 31)}


def reiniciar(db: Session) -> dict[str, int]:
    """Repoe o seed: apaga o movimento, regenera as vagas de hoje, reactiva a equipa.

    Mantem unidades, profissionais, servicos e os 30 utentes do seed; apaga os
    utentes criados durante a demonstracao. Repoe o relogio na hora real.
    """
    relogio.repor()
    if not db.execute(select(models.Unidade.id).limit(1)).first():
        semear(db)
        return contar(db)

    # Apaga o movimento da demonstracao; o historico fica (refaz-se so se estiver
    # desactualizado, em _semear_historico), para o reiniciar continuar rapido.
    da_demo = select(models.Episodio.id).where(~_E_HISTORICO)
    for modelo in _MOVIMENTO:
        if modelo in (models.Atendimento, models.Triagem):
            db.execute(delete(modelo).where(modelo.episodio_id.in_(da_demo)))
        elif modelo is models.Episodio:
            db.execute(delete(modelo).where(~_E_HISTORICO))
        else:
            db.execute(delete(modelo))
    db.execute(delete(models.Vaga))
    db.execute(
        delete(models.Utente).where(
            or_(
                models.Utente.numero_documento_hash.is_(None),
                models.Utente.numero_documento_hash.not_in(_documentos_seed()),
            )
        )
    )
    db.execute(update(models.Profissional).values(activo=True))
    unidades = _semear_unidades(db)
    _semear_vagas(db, unidades)
    _semear_historico(db, unidades)
    db.flush()
    return contar(db)


def _demo(db: Session) -> tuple[models.Unidade, models.Profissional]:
    """A unidade de Nivel 2 do seed e o seu enfermeiro."""
    unidade = _semear_unidades(db)[2]
    enfermeiro = db.execute(
        select(models.Profissional).where(models.Profissional.utilizador == "enfermeiro1")
    ).scalar_one()
    return unidade, enfermeiro


def _chegar(db: Session, unidade: models.Unidade, nome: str, quando: datetime, doc: str) -> models.Episodio:
    relogio.fixar(quando)
    utente = _episodios.obter_ou_criar_utente(
        db, nome=f"{nome} Ficticia", tipo_documento=TipoDocumento.bi, numero_documento=doc
    )
    return _episodios.registar_espontaneo(
        db, utente=utente, unidade_id=unidade.id, especialidade=ESPECIALIDADE_DEMO
    )


def _resumo(ep: models.Episodio, nome: str, lugar=None) -> dict:
    return {
        "nome": nome,
        "senha": ep.senha,
        "cor": ep.triagem.prioridade if ep.triagem else None,
        "hora_chegada": _hhmm(ep.hora_chegada),
        "hora_limite": _hhmm(lugar.item.hora_limite) if lugar else None,
        "posicao": lugar.posicao if lugar else None,
        "minutos_estimados": lugar.minutos_estimados if lugar else None,
    }


def cenario_nove_horas(db: Session) -> dict:
    """Os cinco utentes da seccao 5.1, as 09:00: ordem de chegada contra Fila Zero."""
    reiniciar(db)
    unidade, enfermeiro = _demo(db)
    dia = relogio.agora().astimezone(_episodios.FUSO_LUANDA).date()

    eps = {}
    for i, (nome, (h, m), _) in enumerate(NOVE_HORAS):
        eps[nome] = _chegar(db, unidade, nome, _luanda(dia, h, m), f"DEMO0900{i:02d}")
    relogio.fixar(_luanda(dia, 9, 0))
    for nome, _, cor in NOVE_HORAS:
        _episodios.triar(db, eps[nome], prioridade=cor, enfermeiro_id=enfermeiro.id)

    fila = _episodios.fila_da_unidade(db, unidade.id)
    nomes = {ep.id: nome for nome, ep in eps.items()}
    por_chegada = sorted(eps.items(), key=lambda par: (par[1].hora_chegada, par[1].id))
    return {
        "cenario": "nove_horas",
        "unidade_id": unidade.id,
        "agora": _hhmm(relogio.agora()),
        "fila_zero": [_resumo(l.episodio, nomes[l.episodio.id], l) for l in fila.normal],
        "ordem_chegada": [
            {**_resumo(ep, nome), "posicao": i + 1} for i, (nome, ep) in enumerate(por_chegada)
        ],
        "acessos": {nome: ep.codigo_acesso for nome, ep in eps.items()},
    }


def cenario_josefa(db: Session) -> dict:
    """Josefa com febre, 36 min de espera (6 a frente x 12 min / 2 medicos): sugere malaria."""
    reiniciar(db)
    unidade, enfermeiro = _demo(db)
    dia = relogio.agora().astimezone(_episodios.FUSO_LUANDA).date()

    # Dois medicos de servico (a Dra. Rosa Lima esta de folga neste cenario).
    folga = db.execute(
        select(models.Profissional).where(models.Profissional.utilizador == "medico3")
    ).scalar_one()
    folga.activo = False

    antes = [
        _chegar(db, unidade, f"Utente {i + 1}", _luanda(dia, 8, i), f"DEMOJOS{i:02d}")
        for i in range(6)
    ]
    josefa = _chegar(db, unidade, "Josefa", _luanda(dia, 8, 30), "DEMOJOSEFA")
    relogio.fixar(_luanda(dia, 9, 0))
    for ep in antes:
        _episodios.triar(db, ep, prioridade=Prioridade.amarelo, enfermeiro_id=enfermeiro.id)
    _, sugestoes = _episodios.triar(
        db,
        josefa,
        prioridade=Prioridade.amarelo,
        enfermeiro_id=enfermeiro.id,
        temperatura=38.6,
        sintomas=["febre"],
    )
    lugar = _episodios.lugar_de(_episodios.fila_da_unidade(db, unidade.id), josefa.id)
    return {
        "cenario": "josefa",
        "unidade_id": unidade.id,
        "agora": _hhmm(relogio.agora()),
        "medicos_activos": _episodios.medicos_activos(db, unidade.id),
        "josefa": _resumo(josefa, "Josefa", lugar),
        "sugestoes": [
            {
                "exame": s.exame,
                "sintoma": s.sintoma,
                "duracao_min": s.duracao_min,
                "margem_min": s.margem_min,
                "tempo_espera_min": round(s.tempo_espera_min),
            }
            for s in sugestoes
        ],
        "acessos": {"Josefa": josefa.codigo_acesso},
    }


CENARIOS = {"nove_horas": cenario_nove_horas, "josefa": cenario_josefa}


def unidades_ids(db: Session) -> list[int]:
    return list(db.execute(select(models.Unidade.id)).scalars())
