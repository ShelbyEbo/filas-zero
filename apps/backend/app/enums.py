"""Fonte unica de todos os valores fixos do dominio.

Nenhum outro ficheiro deve redefinir estes valores (regra de ouro 3).
Nomes do dominio em portugues sem acentos; valores em minusculas.
"""

from enum import Enum


class _Str(str, Enum):
    """Enum cujos membros sao tambem strings (serializam para o seu valor)."""

    def __str__(self) -> str:  # pragma: no cover - conveniencia
        return self.value


class Prioridade(_Str):
    vermelho = "vermelho"
    laranja = "laranja"
    amarelo = "amarelo"
    verde = "verde"
    azul = "azul"


class Circuito(_Str):
    rapido = "rapido"
    normal = "normal"


class Origem(_Str):
    marcado = "marcado"
    espontaneo = "espontaneo"


class EstadoEpisodio(_Str):
    marcado = "marcado"
    presente = "presente"
    triado = "triado"
    chamado = "chamado"
    em_atendimento = "em_atendimento"
    concluido = "concluido"
    faltou = "faltou"
    desistiu = "desistiu"
    cancelado = "cancelado"


class GrupoPrioritario(_Str):
    gravida = "gravida"
    idoso = "idoso"
    deficiencia = "deficiencia"
    crianca_colo = "crianca_colo"  # a validar com profissional de saude


class Canal(_Str):
    whatsapp = "whatsapp"
    ussd = "ussd"
    web = "web"
    balcao = "balcao"


class Papel(_Str):
    balcao = "balcao"
    enfermeiro = "enfermeiro"
    medico = "medico"
    direccao = "direccao"
    farmacia = "farmacia"


class TipoVaga(_Str):
    marcacao = "marcacao"
    espontanea = "espontanea"


class EstadoVaga(_Str):
    livre = "livre"
    reservada = "reservada"
    ocupada = "ocupada"
    libertada = "libertada"


class TipoDocumento(_Str):
    bi = "bi"
    cedula = "cedula"
    nenhum = "nenhum"


class EstadoExame(_Str):
    pedido = "pedido"  # o enfermeiro pediu; espera a decisao do medico
    em_curso = "em_curso"  # o medico autorizou
    recusado = "recusado"  # o medico recusou: a consulta mantem a hora
    pronto = "pronto"


class TipoNotificacao(_Str):
    confirmacao = "confirmacao"
    documentos = "documentos"
    atraso = "atraso"
    chamada = "chamada"
    lembrete = "lembrete"


class EstadoNotificacao(_Str):
    pendente = "pendente"
    enviada = "enviada"
    falhou = "falhou"


class EventoTempoReal(_Str):
    FilaActualizada = "FilaActualizada"
    UtenteChamado = "UtenteChamado"
    AlertaUrgente = "AlertaUrgente"
    ResultadoPronto = "ResultadoPronto"


class CanalWS(_Str):
    hospital = "hospital"
    sala = "sala"
    utente = "utente"


class MotivoAviso(_Str):
    """Porque o enfermeiro deve ver ja um utente (vai no AlertaUrgente)."""

    sinal_perigo = "sinal_perigo"  # indicado no balcao, antes da triagem
    piorou = "piorou"  # o proprio utente, pela sua ligacao
    reavaliar = "reavaliar"  # a direccao, quando a espera passa do limite


class NivelCuidado(_Str):
    urgencia = "urgencia"
    hospital = "hospital"
    posto = "posto"


class ResultadoPreTriagem(_Str):
    urgencia = "urgencia"
    marcar = "marcar"


# Prioridades que nunca esperam por ninguem (regra de ouro 8).
PRIORIDADES_URGENTES = (Prioridade.vermelho, Prioridade.laranja)
