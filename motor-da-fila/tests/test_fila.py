from datetime import datetime

import pytest

from app.services.adiantar import autorizar_ate, da_tempo, sugerir_teste_malaria
from app.services.motor_fila import Utente, hora_limite, minutos_ate_consulta, ordenar


def h(texto):  # "09:00" -> data e hora de hoje
    return datetime.strptime("2026-12-18 " + texto, "%Y-%m-%d %H:%M")


ROSA = Utente("A118", "vermelho", h("08:59"))
ANA = Utente("A104", "laranja", h("08:58"))
MARIA = Utente("A087", "verde", h("07:10"))
JOAO = Utente("A092", "amarelo", h("08:20"))
TERESA = Utente("A096", "amarelo", h("08:35"))
CARLOS = Utente("A089", "verde", h("07:50"))
LUISA = Utente("A091", "verde", h("08:15"))
PEDRO = Utente("A095", "azul", h("08:30"))
JOSEFA = Utente("A099", "amarelo", h("08:57"))


def test_ordem_da_fila():
    fila = ordenar([MARIA, JOAO, PEDRO, ANA, ROSA])
    assert [u.senha for u in fila] == ["A118", "A104", "A087", "A092", "A095"]


def test_josefa_fica_em_setimo_e_da_tempo_para_o_teste():
    fila = ordenar([JOSEFA, PEDRO, LUISA, CARLOS, TERESA, JOAO, MARIA, ANA, ROSA])
    posicao = fila.index(JOSEFA) + 1
    assert posicao == 7
    minutos = minutos_ate_consulta(posicao, medicos=2)
    assert minutos == 36
    assert sugerir_teste_malaria("amarelo", True, minutos)


def test_gravida_passa_dentro_da_regra_mas_nunca_urgentes():
    luisa = Utente("A091", "verde", h("08:15"), especial=True)
    assert hora_limite(luisa) == h("09:45")
    fila = ordenar([CARLOS, luisa, ANA, ROSA])
    assert [u.senha for u in fila] == ["A118", "A104", "A091", "A089"]


def test_adiantar():
    assert da_tempo(25) and not da_tempo(24)
    assert not da_tempo(10)
    assert not sugerir_teste_malaria("laranja", True, 60)
    assert not sugerir_teste_malaria("verde", False, 60)


def test_sem_medicos():
    with pytest.raises(ValueError):
        minutos_ate_consulta(2, medicos=0)


def test_prazo_para_o_medico_autorizar():
    assert autorizar_ate(h("09:36")) == h("09:11")  # Josefa, malária: 20 + 5
    assert autorizar_ate(h("09:24"), duracao=10) == h("09:09")  # Teresa, hemoglobina
