"""Grupo prioritario e a reducao de tempo que lhe corresponde (puro).

Nao importa models nem database. O enfermeiro/balcao fornece os factos
(gravidez, deficiencia, idade); aqui so se decide o grupo e os minutos a
subtrair a hora-limite. Um grupo prioritario NUNCA passa a frente de
vermelho ou laranja (isso garante-se no motor da fila, seccao 5.1).

Todos os valores clinicos (idade de idoso, reducao) vem de config/
e estao marcados "a validar com profissional de saude".
"""

from app.enums import GrupoPrioritario


def determinar_grupo(
    *,
    idade: int | None = None,
    gravida: bool = False,
    deficiencia: bool = False,
    crianca_colo: bool = False,
    idade_idoso: int = 60,
) -> GrupoPrioritario | None:
    """Decide o grupo prioritario a partir dos factos fornecidos.

    Devolve None se nenhum se aplicar. Precedencia: gravida, deficiencia,
    crianca_colo, idoso.
    """
    if gravida:
        return GrupoPrioritario.gravida
    if deficiencia:
        return GrupoPrioritario.deficiencia
    if crianca_colo:
        return GrupoPrioritario.crianca_colo
    if idade is not None and idade >= idade_idoso:
        return GrupoPrioritario.idoso
    return None


def reducao_minutos(
    grupo: GrupoPrioritario | None, reducao_grupo_min: int = 30
) -> int:
    """Minutos a subtrair a hora-limite. 0 se nao houver grupo."""
    return reducao_grupo_min if grupo is not None else 0
