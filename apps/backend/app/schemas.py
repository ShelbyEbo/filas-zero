"""O que a API recebe e devolve (Pydantic v2). JSON em snake_case.

Cada fase acrescenta aqui os seus schemas.
"""

from __future__ import annotations

from datetime import date, datetime

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.enums import (
    Canal,
    Circuito,
    EstadoEpisodio,
    EstadoExame,
    GrupoPrioritario,
    NivelCuidado,
    Origem,
    Papel,
    Prioridade,
    ResultadoPreTriagem,
    TipoDocumento,
)

# --- Autenticacao (fase 6) ----------------------------------------------------


class PedidoLogin(BaseModel):
    utilizador: str = Field(min_length=1, max_length=60)
    palavra_passe: str = Field(min_length=1, max_length=200)


class ProfissionalResumo(BaseModel):
    """Quem entrou: o que os ecras do hospital mostram (sem credenciais)."""

    id: int
    nome: str
    papel: Papel
    unidade_id: int
    especialidade: str | None
    consultorio: str | None
    activo: bool


class RespostaLogin(BaseModel):
    access_token: str
    token_type: str = "bearer"
    papel: Papel
    unidade_id: int
    expira_em: datetime
    profissional: ProfissionalResumo


# --- Pre-triagem (fase 7a) ----------------------------------------------------


class PedidoPreTriagem(BaseModel):
    """Codigos de config/sinais_perigo.json e de config/perguntas_pretriagem.json."""

    sinais_perigo: list[str] = Field(default_factory=list, max_length=50)
    respostas: dict[str, str] = Field(default_factory=dict)


class Recomendacao(BaseModel):
    codigo: str
    texto: str


class RespostaPreTriagem(BaseModel):
    resultado: ResultadoPreTriagem
    nivel_cuidado: NivelCuidado
    sinais_perigo: list[str]
    sintomas: list[str]
    recomendacoes: list[Recomendacao]


# --- Marcacoes (fase 7b) --------------------------------------------------------


class VagaLivre(BaseModel):
    id: int
    unidade_id: int
    unidade_nome: str
    municipio: str
    especialidade: str
    inicio: datetime


class DadosUtente(BaseModel):
    """Dados do utente. Documento e telefone guardam-se sempre cifrados."""

    nome: str = Field(min_length=1, max_length=120)
    data_nascimento: date | None = None
    telefone: str | None = Field(default=None, max_length=20)
    tipo_documento: TipoDocumento = TipoDocumento.nenhum
    numero_documento: str | None = Field(default=None, max_length=30)


class PedidoMarcacao(BaseModel):
    vaga_id: int
    utente: DadosUtente
    canal: Canal = Canal.web


class RespostaMarcacao(BaseModel):
    """O codigo_acesso so se devolve ao proprio utente, nesta resposta."""

    episodio_id: int
    senha: str
    codigo_acesso: str
    estado: EstadoEpisodio
    unidade_id: int
    vaga_id: int | None
    hora_marcada: datetime | None
    documentos_necessarios: list[str] = Field(default_factory=list)


class PedidoCancelar(BaseModel):
    codigo_acesso: str = Field(min_length=1, max_length=16)


class PedidoRemarcar(BaseModel):
    codigo_acesso: str = Field(min_length=1, max_length=16)
    vaga_id: int


# --- Chegadas (fase 7c) ---------------------------------------------------------


class PedidoChegada(BaseModel):
    """Confirmacao ao balcao por documento, por senha, ou registo manual.

    - documento: procura o utente; se tiver marcacao hoje confirma-a, senao
      regista-o como espontaneo.
    - senha: confirma a marcacao de hoje com essa senha.
    - manual: regista (ou reencontra pelo documento) e entra como espontaneo.
    """

    modo: Literal["documento", "senha", "manual"]
    numero_documento: str | None = Field(default=None, max_length=30)
    senha: str | None = Field(default=None, max_length=10)
    utente: DadosUtente | None = None
    especialidade: str = Field(default="clinica_geral", max_length=80)
    circuito: Circuito | None = None
    grupo_prioritario: GrupoPrioritario | None = None
    # O balcao viu um sinal de perigo: o enfermeiro recebe um AlertaUrgente.
    sinal_perigo: bool = False

    @model_validator(mode="after")
    def _campos_do_modo(self):
        falta = {
            "documento": self.numero_documento,
            "senha": self.senha,
            "manual": self.utente,
        }[self.modo]
        if not falta:
            campo = {"documento": "numero_documento", "senha": "senha", "manual": "utente"}
            raise ValueError(f"modo {self.modo} exige o campo {campo[self.modo]}")
        return self


class RespostaChegada(BaseModel):
    """codigo_acesso so vem quando o episodio nasce agora (para entregar ao utente)."""

    episodio_id: int
    senha: str
    estado: EstadoEpisodio
    circuito: Circuito
    origem: Origem
    excedente: bool
    grupo_prioritario: GrupoPrioritario | None
    hora_chegada: datetime
    codigo_acesso: str | None = None


# --- Triagem, exames, fila e atendimento (fase 7d) ---------------------------------


class PedidoTriagem(BaseModel):
    """A prioridade e sempre decisao do enfermeiro (cores de Manchester)."""

    prioridade: Prioridade
    temperatura: float | None = Field(default=None, ge=30, le=45)
    oxigenio: float | None = Field(default=None, ge=50, le=100)
    pulso: int | None = Field(default=None, ge=20, le=250)
    peso: float | None = Field(default=None, gt=0, le=300)
    sinais_perigo: list[str] = Field(default_factory=list, max_length=50)
    sintomas: list[str] = Field(default_factory=list, max_length=50)


class SugestaoExame(BaseModel):
    exame: str
    sintoma: str
    duracao_min: int
    margem_min: int
    tempo_espera_min: float


class RespostaTriagem(BaseModel):
    episodio_id: int
    estado: EstadoEpisodio
    prioridade: Prioridade
    posicao: int | None
    minutos_estimados: int | None
    hora_estimada: datetime | None
    hora_limite: datetime | None = None
    sugestoes: list[SugestaoExame]


class PedidoExame(BaseModel):
    episodio_id: int
    tipo: str = Field(min_length=1, max_length=60)
    sugerido_pelo_sistema: bool = False


class PedidoDecisaoExame(BaseModel):
    autorizar: bool


class PedidoResultado(BaseModel):
    resultado: str = Field(min_length=1, max_length=300)


class RespostaExame(BaseModel):
    id: int
    episodio_id: int
    tipo: str
    estado: EstadoExame
    sugerido_pelo_sistema: bool
    pedido_em: datetime
    decidido_em: datetime | None = None
    resultado: str | None
    resultado_em: datetime | None


class ItemFilaResposta(BaseModel):
    """Para o pessoal do hospital (canal autenticado), nunca para a sala."""

    episodio_id: int
    senha: str
    nome: str
    prioridade: Prioridade | None
    grupo_prioritario: GrupoPrioritario | None
    origem: Origem
    excedente: bool
    hora_chegada: datetime
    inicio_espera: datetime
    hora_limite: datetime | None
    posicao: int
    minutos_estimados: int | None
    hora_estimada: datetime | None


class ItemTriagemResposta(BaseModel):
    episodio_id: int
    senha: str
    nome: str
    grupo_prioritario: GrupoPrioritario | None
    hora_chegada: datetime


class RespostaFila(BaseModel):
    unidade_id: int
    normal: list[ItemFilaResposta]
    rapido: list[ItemFilaResposta]
    triagem: list[ItemTriagemResposta]


class PedidoChamar(BaseModel):
    circuito: Circuito = Circuito.normal
    consultorio: str | None = Field(default=None, max_length=40)


class RespostaChamada(BaseModel):
    episodio_id: int
    senha: str
    consultorio: str
    estado: EstadoEpisodio
    hora_chamada: datetime


class PedidoConcluir(BaseModel):
    motivo_confirmado: str = Field(min_length=1, max_length=60)
    destino: str | None = Field(default=None, max_length=60)
    notas: str | None = Field(default=None, max_length=2000)


class PedidoPrioridade(BaseModel):
    prioridade: Prioridade


class PedidoCorrigirUtente(BaseModel):
    utente: DadosUtente
    grupo_prioritario: GrupoPrioritario | None = None


class PedidoNovoProfissional(BaseModel):
    nome: str = Field(min_length=1, max_length=120)
    especialidade: str = Field(min_length=1, max_length=80)
    consultorio: str = Field(min_length=1, max_length=40)


class RespostaNovoProfissional(BaseModel):
    """A palavra-passe temporaria so aparece aqui, uma vez: a direccao entrega-a."""

    profissional: ProfissionalResumo
    utilizador: str
    palavra_passe_temporaria: str


class RespostaEstado(BaseModel):
    episodio_id: int
    senha: str
    estado: EstadoEpisodio


class ExameDoUtente(BaseModel):
    """So o tipo e o estado: o resultado fica para o medico."""

    tipo: str
    nome: str
    estado: EstadoExame


class RespostaAcesso(BaseModel):
    """Pagina do utente: so o seu estado, sem nome nem dados clinicos."""

    senha: str
    estado: EstadoEpisodio
    circuito: Circuito
    posicao: int | None
    minutos_estimados: int | None
    hora_estimada: datetime | None
    consultorio: str | None
    unidade_id: int
    unidade_nome: str
    hora_marcada: datetime | None = None
    hora_chegada: datetime | None = None
    hora_chamada: datetime | None = None
    exame: ExameDoUtente | None = None


# --- Avaliacoes e painel (fase 10) ------------------------------------------------


class PedidoAvaliacao(BaseModel):
    codigo_acesso: str = Field(min_length=1, max_length=16)
    nota: int = Field(ge=1, le=5)
    comentario: str | None = Field(default=None, max_length=500)


class RespostaAvaliacao(BaseModel):
    """Sem id da avaliacao: nada que a ligue de volta a quem avaliou."""

    registada: bool = True
    semana: str


# --- Demonstracao (fase 11) --------------------------------------------------------


class PedidoFixarRelogio(BaseModel):
    instante: datetime  # com fuso (ex. 2026-12-18T09:00:00+01:00)


class PedidoAvancarRelogio(BaseModel):
    minutos: float = Field(gt=0, le=24 * 60)


class RespostaRelogio(BaseModel):
    agora: datetime
    fixo: bool


# --- Canais e simulador (fase 12) ---------------------------------------------------


class PedidoSimulador(BaseModel):
    """Mensagem de um simulador do frontend (WhatsApp ou USSD)."""

    canal: Literal["whatsapp", "ussd"]
    identificador: str = Field(min_length=1, max_length=40)  # telefone simulado
    texto: str | None = Field(default=None, max_length=200)


class OpcaoEcra(BaseModel):
    tecla: str
    rotulo: str


class RespostaSimulador(BaseModel):
    texto: str
    opcoes: list[OpcaoEcra]
    fim: bool
    texto_livre: bool
    ussd: str  # o ecra tal como a operadora o mostraria
    whatsapp: dict | None  # botoes/lista tal como iriam para a Meta
    episodio_id: int | None
