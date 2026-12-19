"""As 13 tabelas do sistema (seccao 4).

SQLAlchemy 2.0 (estilo Mapped). Datas em UTC com fuso (timezone=True).
Os valores de enum guardam-se como texto (os valores de app/enums.py); a
validacao faz-se na camada de servicos/schemas, nao na base de dados.

Documento e telefone guardam-se SEMPRE cifrados, com um hash HMAC para
pesquisa (regra de ouro 9). Nunca se guarda o valor em claro.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.services import relogio


def _agora() -> datetime:
    return relogio.agora()


class Unidade(Base):
    __tablename__ = "unidades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    municipio: Mapped[str] = mapped_column(String(120), nullable=False)
    nivel: Mapped[int] = mapped_column(Integer, nullable=False)  # 1 a 3
    quota_marcacao: Mapped[float] = mapped_column(Float, default=0.60, nullable=False)
    tolerancia_falta_min: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    modulos: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    __table_args__ = (UniqueConstraint("nome", "municipio", name="uq_unidade_nome_municipio"),)


class Profissional(Base):
    __tablename__ = "profissionais"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id"), nullable=False, index=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    utilizador: Mapped[str] = mapped_column(String(60), nullable=False, unique=True, index=True)
    palavra_passe_hash: Mapped[str] = mapped_column(String(200), nullable=False)
    papel: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    especialidade: Mapped[str | None] = mapped_column(String(80), nullable=True)
    consultorio: Mapped[str | None] = mapped_column(String(40), nullable=True)
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Servico(Base):
    __tablename__ = "servicos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id"), nullable=False, index=True)
    especialidade: Mapped[str] = mapped_column(String(80), nullable=False)
    circuito: Mapped[str] = mapped_column(String(20), nullable=False)
    documentos_necessarios: Mapped[list | None] = mapped_column(JSON, nullable=True)
    duracao_media_min: Mapped[int] = mapped_column(Integer, default=12, nullable=False)


class Vaga(Base):
    __tablename__ = "vagas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id"), nullable=False, index=True)
    especialidade: Mapped[str] = mapped_column(String(80), nullable=False)
    inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    tipo: Mapped[str] = mapped_column(String(20), nullable=False)  # marcacao | espontanea
    estado: Mapped[str] = mapped_column(String(20), default="livre", nullable=False, index=True)


class Utente(Base):
    __tablename__ = "utentes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    data_nascimento: Mapped[date | None] = mapped_column(Date, nullable=True)
    telefone_cifrado: Mapped[str | None] = mapped_column(Text, nullable=True)
    telefone_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    tipo_documento: Mapped[str] = mapped_column(String(20), default="nenhum", nullable=False)
    numero_documento_cifrado: Mapped[str | None] = mapped_column(Text, nullable=True)
    numero_documento_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)


class Episodio(Base):
    __tablename__ = "episodios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    utente_id: Mapped[int] = mapped_column(ForeignKey("utentes.id"), nullable=False, index=True)
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id"), nullable=False, index=True)
    vaga_id: Mapped[int | None] = mapped_column(ForeignKey("vagas.id"), nullable=True)
    servico_id: Mapped[int | None] = mapped_column(ForeignKey("servicos.id"), nullable=True)
    senha: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    codigo_acesso: Mapped[str] = mapped_column(String(16), nullable=False, unique=True, index=True)
    canal: Mapped[str] = mapped_column(String(20), nullable=False)
    circuito: Mapped[str] = mapped_column(String(20), nullable=False)
    origem: Mapped[str] = mapped_column(String(20), nullable=False)
    estado: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    grupo_prioritario: Mapped[str | None] = mapped_column(String(20), nullable=True)
    excedente: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    hora_marcada: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    hora_chegada: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    hora_chamada: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora, nullable=False)
    avaliacao_pedida: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Aviso ao enfermeiro (sinal de perigo no balcao, utente piorou, direccao pede
    # reavaliacao). Fica ate a triagem seguinte.
    aviso: Mapped[str | None] = mapped_column(String(20), nullable=True)
    aviso_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    triagem: Mapped[Triagem | None] = relationship(back_populates="episodio", uselist=False)
    utente: Mapped[Utente] = relationship()


class Triagem(Base):
    __tablename__ = "triagens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    episodio_id: Mapped[int] = mapped_column(
        ForeignKey("episodios.id"), nullable=False, unique=True, index=True
    )
    prioridade: Mapped[str] = mapped_column(String(20), nullable=False)
    temperatura: Mapped[float | None] = mapped_column(Float, nullable=True)
    oxigenio: Mapped[float | None] = mapped_column(Float, nullable=True)  # SpO2 em %
    pulso: Mapped[int | None] = mapped_column(Integer, nullable=True)  # bpm
    peso: Mapped[float | None] = mapped_column(Float, nullable=True)
    sinais_perigo: Mapped[list | None] = mapped_column(JSON, nullable=True)
    enfermeiro_id: Mapped[int] = mapped_column(ForeignKey("profissionais.id"), nullable=False)
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora, nullable=False)

    episodio: Mapped[Episodio] = relationship(back_populates="triagem")


class Exame(Base):
    __tablename__ = "exames"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    episodio_id: Mapped[int] = mapped_column(ForeignKey("episodios.id"), nullable=False, index=True)
    tipo: Mapped[str] = mapped_column(String(60), nullable=False)
    estado: Mapped[str] = mapped_column(String(20), default="pedido", nullable=False)
    sugerido_pelo_sistema: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    pedido_por: Mapped[int | None] = mapped_column(ForeignKey("profissionais.id"), nullable=True)
    pedido_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora, nullable=False)
    # Decisao do medico: autorizar (em_curso) ou recusar (recusado).
    decidido_por: Mapped[int | None] = mapped_column(ForeignKey("profissionais.id"), nullable=True)
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resultado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resultado: Mapped[str | None] = mapped_column(String(300), nullable=True)


class Atendimento(Base):
    __tablename__ = "atendimentos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    episodio_id: Mapped[int] = mapped_column(
        ForeignKey("episodios.id"), nullable=False, unique=True, index=True
    )
    medico_id: Mapped[int] = mapped_column(ForeignKey("profissionais.id"), nullable=False)
    consultorio: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # Nulo entre a chamada (hora_chamada) e o inicio real da consulta.
    inicio: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fim: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    motivo_confirmado: Mapped[str | None] = mapped_column(String(60), nullable=True)
    destino: Mapped[str | None] = mapped_column(String(60), nullable=True)  # config/destinos.json
    notas: Mapped[str | None] = mapped_column(Text, nullable=True)  # nunca vai para logs ou auditoria


class Avaliacao(Base):
    """Anonima: SEM episodio_id e sem hora exacta, so a semana (seccao 5.7)."""

    __tablename__ = "avaliacoes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id"), nullable=False, index=True)
    semana: Mapped[str] = mapped_column(String(10), nullable=False)  # ex. 2026-W51
    nota: Mapped[int] = mapped_column(Integer, nullable=False)  # 1 a 5
    comentario: Mapped[str | None] = mapped_column(String(500), nullable=True)


class Auditoria(Base):
    """Sem dados pessoais no detalhe (regra de ouro 9 / seccao 5.7)."""

    __tablename__ = "auditoria"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    utilizador_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    papel: Mapped[str | None] = mapped_column(String(20), nullable=True)
    accao: Mapped[str] = mapped_column(String(60), nullable=False)
    entidade: Mapped[str] = mapped_column(String(60), nullable=False)
    entidade_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    detalhe: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora, nullable=False)


class SessaoCanal(Base):
    __tablename__ = "sessoes_canal"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    canal: Mapped[str] = mapped_column(String(20), nullable=False)
    identificador: Mapped[str] = mapped_column(String(80), nullable=False)
    estado: Mapped[str | None] = mapped_column(String(40), nullable=True)
    dados: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    actualizada_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_agora, onupdate=_agora, nullable=False
    )

    __table_args__ = (
        UniqueConstraint("canal", "identificador", name="uq_sessao_canal_identificador"),
    )


class Notificacao(Base):
    __tablename__ = "notificacoes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    episodio_id: Mapped[int] = mapped_column(ForeignKey("episodios.id"), nullable=False, index=True)
    canal: Mapped[str] = mapped_column(String(20), nullable=False)
    tipo: Mapped[str] = mapped_column(String(20), nullable=False)
    estado: Mapped[str] = mapped_column(String(20), default="pendente", nullable=False)
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora, nullable=False)
    enviada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
