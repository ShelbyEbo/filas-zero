"""Conversa: a mesma maquina de estados para USSD, WhatsApp e simuladores.

Independente do canal: devolve um `Ecra` (texto + opcoes numeradas) que cada
adaptador desenha a sua maneira (USSD: CON/END; WhatsApp: botoes ou lista).
O estado vive em `sessoes_canal` (unico por canal e identificador).

Percurso:
  sinais     -> paginas com os sinais de perigo ("0 Nenhum destes").
                Qualquer sinal TERMINA a conversa com urgencia (seccao 5.6).
  pergunta   -> as perguntas da pre-triagem, uma por ecra.
  unidade    -> unidades com vagas de marcacao (as do nivel de cuidado primeiro).
  hora       -> proximas horas livres nessa unidade.
  nome       -> resposta livre.
  confirmar  -> 1 Sim / 2 Nao.
  fim        -> senha e codigo de acesso. A proxima mensagem recomeca.

Cada ecra guarda em `dados["teclas"]` o mapa tecla -> valor; a resposta
seguinte interpreta-se por esse mapa. Todos os ecras cabem em 160 caracteres
(com o prefixo "CON "/"END " do USSD): as listas longas paginam com "9 Mais".

Os mesmos ficheiros de config/ da pre-triagem web (sinais_perigo.json e
perguntas_pretriagem.json). Nunca diagnostica e nunca manda ficar em casa.
O servico nao faz commit (regra de ouro 5).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.enums import Canal, NivelCuidado, ResultadoPreTriagem
from app.erros import ConflitoVaga
from app.services import episodios, relogio, sinais_perigo, vagas

LIMITE_ECRA = 160 - 4  # o USSD acrescenta "CON " ou "END "
# Espaco guardado para um aviso antes do titulo ("Opcao invalida. ", ...). A
# paginacao calcula-se sempre com esta reserva, para que as paginas (e o
# "9 Mais") sejam as mesmas com ou sem aviso.
RESERVA_AVISO = 32
TECLA_MAIS = "9"
TECLA_NENHUM = "0"
PALAVRAS_RECOMECO = {"menu", "inicio", "ola", "oi", "recomecar"}
ESPECIALIDADE = "clinica_geral"
MAX_UNIDADES = 3
MAX_HORAS = 4
MAX_IDS_GUARDADOS = 20  # idempotencia do WhatsApp (seccao 4, notas)


@dataclass
class Ecra:
    texto: str
    opcoes: list[tuple[str, str]] = field(default_factory=list)  # (tecla, rotulo)
    fim: bool = False
    texto_livre: bool = False
    episodio_id: int | None = None

    def desenhar(self) -> str:
        """Texto simples com as opcoes numeradas (USSD, SMS, simulador)."""
        return "\n".join([self.texto, *(f"{t} {r}" for t, r in self.opcoes)])


# --- Paginacao -------------------------------------------------------------------------


def _cabe(texto: str, linhas: list[str]) -> bool:
    return RESERVA_AVISO + len("\n".join([texto, *linhas])) <= LIMITE_ECRA


def _paginar(
    titulo: str, itens: list[tuple[str, str]], fixas: list[tuple[str, str, str]] = ()
) -> list[tuple[list[tuple[str, str]], dict[str, str]]]:
    """Divide (rotulo, valor) em paginas que cabem num ecra.

    Cada pagina: opcoes [(tecla, rotulo)] e teclas {tecla: valor}. Numeracao
    1..8 por pagina; "9 Mais" nas paginas que nao sao a ultima; `fixas`
    (tecla, rotulo, valor) aparecem em todas as paginas.
    """
    fixas = list(fixas)
    linhas_fixas = [f"{t} {r}" for t, r, _ in fixas]
    paginas = []
    resto = list(itens)
    while resto:
        pagina: list[tuple[str, str]] = []
        while resto and len(pagina) < 8:
            candidato = pagina + [resto[0]]
            linhas = [f"{i} {r}" for i, (r, _) in enumerate(candidato, 1)]
            mais = [f"{TECLA_MAIS} Mais"] if len(resto) > 1 else []
            if not _cabe(titulo, linhas + mais + linhas_fixas):
                break
            pagina.append(resto.pop(0))
        if not pagina:
            raise ValueError(f"opcao demasiado longa para um ecra: {resto[0][0]!r}")
        opcoes = [(str(i), r) for i, (r, _) in enumerate(pagina, 1)]
        teclas = {str(i): v for i, (_, v) in enumerate(pagina, 1)}
        if resto:
            opcoes.append((TECLA_MAIS, "Mais"))
            teclas[TECLA_MAIS] = "mais"
        for tecla, rotulo, valor in fixas:
            opcoes.append((tecla, rotulo))
            teclas[tecla] = valor
        paginas.append((opcoes, teclas))
    return paginas


# --- Sessao ----------------------------------------------------------------------------


def obter_sessao(db: Session, canal: str, identificador: str) -> models.SessaoCanal:
    """A sessao deste canal e identificador (criada se nao existir), bloqueada."""
    sessao = db.execute(
        select(models.SessaoCanal)
        .where(models.SessaoCanal.canal == canal, models.SessaoCanal.identificador == identificador)
        .with_for_update()
    ).scalar_one_or_none()
    if sessao is None:
        sessao = models.SessaoCanal(canal=canal, identificador=identificador, estado=None, dados={})
        db.add(sessao)
        db.flush()
    return sessao


def _guardar(sessao: models.SessaoCanal, estado: str | None, dados: dict) -> None:
    sessao.estado = estado
    sessao.dados = dict(dados)  # nova referencia: o SQLAlchemy grava o JSON
    sessao.actualizada_em = relogio.agora()


def ja_processada(sessao: models.SessaoCanal, mensagem_id: str) -> bool:
    """Idempotencia: True se este id ja foi visto; senao, guarda-o (ultimos 20)."""
    dados = dict(sessao.dados or {})
    ids = list(dados.get("ultimos_ids", []))
    if mensagem_id in ids:
        return True
    dados["ultimos_ids"] = (ids + [mensagem_id])[-MAX_IDS_GUARDADOS:]
    sessao.dados = dados
    return False


def registar_entrada(sessao: models.SessaoCanal) -> None:
    """Hora da ultima mensagem do utente: abre a janela de 24 h do WhatsApp."""
    dados = dict(sessao.dados or {})
    dados["ultima_entrada"] = relogio.agora().isoformat()
    sessao.dados = dados


# --- Ecras -----------------------------------------------------------------------------


def _ecra_paginado(dados, estado, titulo, itens, fixas=(), aviso="") -> Ecra:
    paginas = _paginar(titulo, itens, fixas)
    pagina = min(dados.get("pagina", 0), len(paginas) - 1)
    opcoes, teclas = paginas[pagina]
    dados.update(estado=estado, pagina=pagina, teclas=teclas, n_paginas=len(paginas))
    return Ecra(texto=(aviso + titulo) if aviso else titulo, opcoes=opcoes)


def _ecra_sinais(dados: dict, aviso: str = "") -> Ecra:
    sinais = sinais_perigo.carregar_sinais()["sinais"]
    itens = [(s["texto"], f"sinal:{s['codigo']}") for s in sinais]
    paginas = _paginar("Tem algum destes sinais?", itens, [(TECLA_NENHUM, "Nenhum destes", "nenhum")])
    # Nos sinais nao ha "9 Mais": "0 Nenhum destes" passa a pagina seguinte.
    pagina = dados.get("pagina", 0)
    opcoes, teclas = paginas[pagina]
    opcoes = [(t, r) for t, r in opcoes if t != TECLA_MAIS]
    teclas = {t: v for t, v in teclas.items() if t != TECLA_MAIS}
    dados.update(estado="sinais", pagina=pagina, teclas=teclas, n_paginas=len(paginas))
    return Ecra(texto=aviso + "Tem algum destes sinais?", opcoes=opcoes)


def _ecra_pergunta(dados: dict, aviso: str = "") -> Ecra:
    pergunta = sinais_perigo.carregar_perguntas()["perguntas"][dados["pergunta"]]
    itens = [(o["texto"], f"op:{o['codigo']}") for o in pergunta["opcoes"]]
    return _ecra_paginado(dados, "pergunta", pergunta["texto"], itens, aviso=aviso)


def _ordem_niveis(nivel: str | None) -> list[int]:
    return [1, 2, 3] if nivel == NivelCuidado.posto.value else [2, 3, 1]


def _ecra_unidades(db: Session, dados: dict, aviso: str = "") -> Ecra:
    livres = vagas.listar_para_marcacao(db, especialidade=ESPECIALIDADE, limite=500)
    unidades: dict[int, models.Unidade] = {}
    for _, u in livres:
        unidades.setdefault(u.id, u)
    ordem = _ordem_niveis(dados.get("nivel_cuidado"))
    escolhidas = sorted(unidades.values(), key=lambda u: (ordem.index(u.nivel), u.nome))[:MAX_UNIDADES]
    if not escolhidas:
        dados.update(estado="fim", teclas={})
        return Ecra(
            texto="Sem vagas para marcar. Pode ir sem marcacao: ninguem e recusado.", fim=True
        )
    itens = [(u.nome[:40], f"u:{u.id}") for u in escolhidas]
    return _ecra_paginado(dados, "unidade", "Escolha a unidade:", itens, aviso=aviso)


def _ecra_horas(db: Session, dados: dict, aviso: str = "") -> Ecra:
    livres = vagas.listar_livres(
        db, unidade_ids=[dados["unidade_id"]], especialidade=ESPECIALIDADE, tipo="marcacao"
    )
    por_hora: dict = {}
    for v in livres:
        por_hora.setdefault(v.inicio, v)
    proximas = list(por_hora.values())[:MAX_HORAS]
    if not proximas:
        dados.pop("unidade_id", None)
        dados["pagina"] = 0
        return _ecra_unidades(db, dados, aviso="Ja nao ha horas nessa unidade. ")
    itens = [
        (v.inicio.astimezone(episodios.FUSO_LUANDA).strftime("%d/%m %H:%M"), f"v:{v.id}")
        for v in proximas
    ]
    return _ecra_paginado(dados, "hora", "Escolha a hora:", itens, aviso=aviso)


def _ecra_nome(dados: dict, aviso: str = "") -> Ecra:
    dados.update(estado="nome", teclas={})
    return Ecra(texto=aviso + "Escreva o nome de quem vai a consulta:", texto_livre=True)


def _ecra_confirmar(db: Session, dados: dict) -> Ecra:
    vaga = db.get(models.Vaga, dados["vaga_id"])
    unidade = db.get(models.Unidade, vaga.unidade_id)
    hora = vaga.inicio.astimezone(episodios.FUSO_LUANDA).strftime("%d/%m as %H:%M")
    dados.update(estado="confirmar", teclas={"1": "sim", "2": "nao"})
    return Ecra(
        texto=f"Confirma {dados['nome'][:30]} em {unidade.nome[:40]}, {hora}?",
        opcoes=[("1", "Sim"), ("2", "Nao")],
    )


def _urgencia(dados: dict) -> Ecra:
    texto = sinais_perigo.carregar_perguntas()["recomendacoes"]["urgencia"]
    dados.update(estado="fim", teclas={})
    return Ecra(texto=f"URGENCIA. {texto}", fim=True)


# --- Motor ----------------------------------------------------------------------------


def _recomecar(dados: dict) -> dict:
    """Conversa nova; guarda so a idempotencia e a janela do WhatsApp."""
    return {k: dados[k] for k in ("ultimos_ids", "ultima_entrada") if k in dados}


def processar(
    db: Session,
    *,
    canal: Canal | str,
    sessao: models.SessaoCanal,
    entrada: str | None,
    telefone: str | None = None,
) -> Ecra:
    """Avanca a conversa com a entrada do utente e devolve o proximo ecra.

    `canal` e o canal do episodio (whatsapp, ussd, web). O telefone usa-se so
    para criar o utente (cifrado); nunca fica na sessao.
    """
    dados = dict(sessao.dados or {})
    texto = (entrada or "").strip()
    estado = sessao.estado

    if estado in (None, "fim") or texto.lower() in PALAVRAS_RECOMECO:
        dados = _recomecar(dados)
        dados.update(pagina=0, respostas={})
        ecra = _ecra_sinais(dados)
        _guardar(sessao, dados["estado"], dados)
        return ecra

    ecra = _passo(db, canal, dados, estado, texto, telefone)
    if ecra.fim:
        dados = {**_recomecar(dados), "estado": "fim"}
    _guardar(sessao, dados.get("estado"), dados)
    return ecra


def _passo(db, canal, dados, estado, texto, telefone) -> Ecra:
    teclas = dados.get("teclas") or {}
    invalida = "Opcao invalida. "

    if estado == "nome":
        nome = " ".join(texto.split())[:120]
        if len(nome) < 2:
            return _ecra_nome(dados, aviso="Nome invalido. ")
        dados["nome"] = nome
        return _ecra_confirmar(db, dados)

    valor = teclas.get(texto)
    if valor is None:
        return _repetir(db, dados, estado, invalida)

    if valor == "mais":
        dados["pagina"] = dados.get("pagina", 0) + 1
        return _repetir(db, dados, estado)

    if estado == "sinais":
        if valor.startswith("sinal:"):
            return _urgencia(dados)  # qualquer sinal de perigo termina a conversa
        if dados["pagina"] + 1 < dados["n_paginas"]:
            dados["pagina"] += 1
            return _ecra_sinais(dados)
        dados.update(pergunta=0, pagina=0)
        return _ecra_pergunta(dados)

    if estado == "pergunta":
        perguntas = sinais_perigo.carregar_perguntas()["perguntas"]
        dados["respostas"][perguntas[dados["pergunta"]]["codigo"]] = valor.removeprefix("op:")
        if dados["pergunta"] + 1 < len(perguntas):
            dados.update(pergunta=dados["pergunta"] + 1, pagina=0)
            return _ecra_pergunta(dados)
        avaliacao = sinais_perigo.avaliar_com_config(sinais_perigo=[], respostas=dados["respostas"])
        if avaliacao.resultado == ResultadoPreTriagem.urgencia:  # pragma: no cover - defensivo
            return _urgencia(dados)
        dados.update(nivel_cuidado=avaliacao.nivel_cuidado.value, sintomas=avaliacao.sintomas, pagina=0)
        return _ecra_unidades(db, dados)

    if estado == "unidade":
        dados.update(unidade_id=int(valor.removeprefix("u:")), pagina=0)
        return _ecra_horas(db, dados)

    if estado == "hora":
        dados["vaga_id"] = int(valor.removeprefix("v:"))
        return _ecra_nome(dados)

    if estado == "confirmar":
        if valor == "nao":
            dados.update(pagina=0)
            dados.pop("vaga_id", None)
            return _ecra_horas(db, dados, aviso="Escolha outra hora. ")
        return _marcar(db, canal, dados, telefone)

    return _repetir(db, dados, estado, invalida)  # pragma: no cover


def _repetir(db, dados, estado, aviso="") -> Ecra:
    if estado == "sinais":
        return _ecra_sinais(dados, aviso)
    if estado == "pergunta":
        return _ecra_pergunta(dados, aviso)
    if estado == "unidade":
        return _ecra_unidades(db, dados, aviso)
    if estado == "hora":
        return _ecra_horas(db, dados, aviso)
    if estado == "confirmar":
        ecra = _ecra_confirmar(db, dados)
        ecra.texto = aviso + ecra.texto
        return ecra
    return _ecra_nome(dados, aviso)


def _marcar(db, canal, dados, telefone) -> Ecra:
    utente = episodios.obter_ou_criar_utente(db, nome=dados["nome"], telefone=telefone)
    try:
        with db.begin_nested():
            ep = episodios.marcar(db, vaga_id=dados["vaga_id"], utente=utente, canal=canal)
    except ConflitoVaga:
        dados.pop("vaga_id", None)
        dados["pagina"] = 0
        return _ecra_horas(db, dados, aviso="Essa hora ja foi ocupada. ")

    from app.services import notificacoes  # tardio: notificacoes usa este modulo

    notificacoes.preparar_marcacao(db, ep)
    hora = ep.hora_marcada.astimezone(episodios.FUSO_LUANDA).strftime("%d/%m %H:%M")
    tolerancia = db.get(models.Unidade, ep.unidade_id).tolerancia_falta_min
    dados.update(estado="fim", teclas={})
    return Ecra(
        texto=(
            f"Marcado {hora}. Senha {ep.senha}. Codigo {ep.codigo_acesso}. "
            f"Chegue a hora: tolerancia de {tolerancia} min."
        ),
        fim=True,
        episodio_id=ep.id,
    )


def janela_whatsapp_aberta(db: Session, identificador: str) -> bool:
    """O utente escreveu nas ultimas 24 h? Fora disso, so modelos aprovados."""
    sessao = db.execute(
        select(models.SessaoCanal).where(
            models.SessaoCanal.canal == Canal.whatsapp.value,
            models.SessaoCanal.identificador == identificador,
        )
    ).scalar_one_or_none()
    ultima = (sessao.dados or {}).get("ultima_entrada") if sessao else None
    if not ultima:
        return False
    return relogio.agora() - datetime.fromisoformat(ultima) < timedelta(hours=24)
