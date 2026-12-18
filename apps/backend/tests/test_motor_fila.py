"""Testes do motor da fila (funcoes puras, sem base de dados) - seccao 5.1/5.2."""

from datetime import datetime, timezone

from app.enums import Circuito, Origem, Prioridade
from app.services import motor_fila
from app.services.motor_fila import ItemFila
from app.services.prioridade_grupo import reducao_minutos

# Tempos-alvo como em config/regras_clinicas.yaml (minutos).
TEMPOS = {"laranja": 10, "amarelo": 60, "verde": 120, "azul": 240}


def _dt(h, m):
    return datetime(2026, 12, 18, h, m, tzinfo=timezone.utc)


def _normal(id, prioridade, inicio, *, hora_triagem=None):
    return motor_fila.construir_item(
        id=id,
        prioridade=prioridade,
        origem=Origem.espontaneo,
        hora_chegada=inicio,
        hora_triagem=hora_triagem,
        tempos_alvo=TEMPOS,
    )


def test_exemplo_nove_horas():
    """Rosa, Ana, Maria, Joao, Pedro -> ordem 1..5."""
    rosa = _normal(1, Prioridade.vermelho, _dt(8, 59), hora_triagem=_dt(8, 59))
    ana = _normal(2, Prioridade.laranja, _dt(8, 58), hora_triagem=_dt(8, 58))
    maria = _normal(3, Prioridade.verde, _dt(7, 10))   # limite 09:10
    joao = _normal(4, Prioridade.amarelo, _dt(8, 20))  # limite 09:20
    pedro = _normal(5, Prioridade.azul, _dt(8, 30))    # limite 12:30

    assert maria.hora_limite == _dt(9, 10)
    assert joao.hora_limite == _dt(9, 20)
    assert pedro.hora_limite == _dt(12, 30)

    ordem = motor_fila.ordenar([pedro, joao, maria, ana, rosa])
    assert [i.id for i in ordem] == [1, 2, 3, 4, 5]


def test_grupo_prioritario_passa_a_frente_de_verde():
    """Idoso amarelo (limite 30 min mais cedo) passa a frente de um verde."""
    verde = _normal(10, Prioridade.verde, _dt(8, 0))  # limite 10:00
    idoso_amarelo = motor_fila.construir_item(
        id=11,
        prioridade=Prioridade.amarelo,
        origem=Origem.espontaneo,
        hora_chegada=_dt(9, 0),
        tempos_alvo=TEMPOS,
        reducao_min=reducao_minutos(True, 30),  # 60 - 30 -> limite 09:30
    )
    assert idoso_amarelo.hora_limite == _dt(9, 30)
    ordem = motor_fila.ordenar([verde, idoso_amarelo])
    assert [i.id for i in ordem] == [11, 10]


def test_grupo_nunca_passa_vermelho_ou_laranja():
    vermelho = _normal(1, Prioridade.vermelho, _dt(8, 59), hora_triagem=_dt(8, 59))
    laranja = _normal(2, Prioridade.laranja, _dt(8, 58), hora_triagem=_dt(8, 58))
    idoso_amarelo = motor_fila.construir_item(
        id=3,
        prioridade=Prioridade.amarelo,
        origem=Origem.espontaneo,
        hora_chegada=_dt(6, 0),  # limite muito cedo
        tempos_alvo=TEMPOS,
        reducao_min=30,
    )
    ordem = motor_fila.ordenar([idoso_amarelo, laranja, vermelho])
    assert [i.id for i in ordem][:2] == [1, 2]
    assert ordem[-1].id == 3


def test_empate_desempata_por_inicio_e_depois_id():
    # Mesmo hora_limite (09:20), inicios diferentes.
    amarelo = _normal(20, Prioridade.amarelo, _dt(8, 20))  # limite 09:20
    verde = _normal(21, Prioridade.verde, _dt(7, 20))      # limite 09:20
    assert amarelo.hora_limite == verde.hora_limite == _dt(9, 20)
    ordem = motor_fila.ordenar([amarelo, verde])
    # inicio de espera mais cedo (verde, 07:20) vem primeiro.
    assert [i.id for i in ordem] == [21, 20]

    # Mesmo limite E mesmo inicio -> desempata por id.
    a = ItemFila(id=31, prioridade=Prioridade.amarelo, inicio_espera=_dt(8, 0), hora_limite=_dt(9, 0))
    b = ItemFila(id=30, prioridade=Prioridade.amarelo, inicio_espera=_dt(8, 0), hora_limite=_dt(9, 0))
    assert [i.id for i in motor_fila.ordenar([a, b])] == [30, 31]


def test_inicio_espera_marcado_cedo_e_atrasado():
    # Marcado que chega cedo conta desde a hora marcada.
    cedo = motor_fila.inicio_espera(Origem.marcado, _dt(8, 30), hora_marcada=_dt(9, 0))
    assert cedo == _dt(9, 0)
    # Marcado atrasado conta desde a chegada.
    atrasado = motor_fila.inicio_espera(Origem.marcado, _dt(9, 20), hora_marcada=_dt(9, 0))
    assert atrasado == _dt(9, 20)
    # Espontaneo conta sempre desde a chegada.
    esp = motor_fila.inicio_espera(Origem.espontaneo, _dt(9, 5))
    assert esp == _dt(9, 5)


def test_estimativa():
    assert motor_fila.estimar_hora(6, 12, 2) == 36
    # arredonda para cima
    assert motor_fila.estimar_hora(5, 12, 2) == 30
    assert motor_fila.estimar_hora(7, 12, 2) == 42
    # sem medicos -> None
    assert motor_fila.estimar_hora(6, 12, 0) is None


def test_circuito_rapido_por_chegada():
    a = ItemFila(id=1, prioridade=Prioridade.verde, inicio_espera=_dt(9, 0),
                 circuito=Circuito.rapido, hora_chegada=_dt(9, 5))
    b = ItemFila(id=2, prioridade=Prioridade.verde, inicio_espera=_dt(9, 0),
                 circuito=Circuito.rapido, hora_chegada=_dt(9, 1))
    assert [i.id for i in motor_fila.ordenar_rapido([a, b])] == [2, 1]
