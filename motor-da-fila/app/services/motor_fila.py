"""Ordena a fila e prevê a hora de cada utente. Não usa base de dados nem internet."""
from dataclasses import dataclass
from datetime import datetime, timedelta

# Minutos que cada cor pode esperar. Validar com o protocolo da unidade.
TEMPO_ALVO = {"vermelho": 0, "laranja": 10, "amarelo": 60, "verde": 120, "azul": 240}
DESCONTO_ESPECIAL = 30  # minutos a menos para grávidas, idosos e pessoas com deficiência


@dataclass
class Utente:
    senha: str
    cor: str
    inicio_espera: datetime  # hora marcada ou, sem marcação, hora de chegada
    especial: bool = False


def hora_limite(u: Utente) -> datetime:
    """Até quando esta pessoa deve ser atendida."""
    minutos = TEMPO_ALVO[u.cor]
    if u.especial and u.cor not in ("vermelho", "laranja"):
        minutos -= DESCONTO_ESPECIAL
    return u.inicio_espera + timedelta(minutes=minutos)


def chave(u: Utente):
    """O Python ordena pelo grupo e, dentro do grupo, pela hora."""
    if u.cor == "vermelho":
        return (0, u.inicio_espera)
    if u.cor == "laranja":
        return (1, u.inicio_espera)
    return (2, hora_limite(u))


def ordenar(fila: list[Utente]) -> list[Utente]:
    return sorted(fila, key=chave)


def minutos_ate_consulta(posicao: int, medicos: int, duracao_media: int = 12) -> int:
    """posicao começa em 1. O primeiro da fila espera 0 minutos."""
    if medicos < 1:
        raise ValueError("É preciso pelo menos um médico activo")
    return round((posicao - 1) * duracao_media / medicos)
