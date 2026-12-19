"""Testes do «Da Tempo» (adiantar.py, funcao pura, sem base de dados) - seccao 5.3."""

from datetime import timedelta

from app.enums import Prioridade
from app.services import adiantar, relogio

# Como em config/regras_clinicas.yaml.
EXAMES = {"malaria": {"sintoma": "febre", "duracao_min": 20, "margem_min": 5}}


def _sugerir(prioridade=Prioridade.amarelo, sintomas=("febre",), espera_min=36, pedidos=()):
    agora = relogio.agora()
    return adiantar.sugerir(
        prioridade=prioridade,
        sintomas=sintomas,
        hora_estimada=agora + timedelta(minutes=espera_min),
        agora=agora,
        exames_config=EXAMES,
        exames_pedidos=pedidos,
    )


def test_josefa_36_min_sugere_malaria():
    sugestoes = _sugerir(espera_min=36)
    assert [s.exame for s in sugestoes] == ["malaria"]
    assert sugestoes[0].tempo_espera_min == 36


def test_24_min_nao_sugere():
    assert _sugerir(espera_min=24) == []


def test_limite_exacto_25_min_sugere():
    # tempo_espera >= duracao + margem (20 + 5).
    assert len(_sugerir(espera_min=25)) == 1


def test_vermelho_e_laranja_nunca_sugerem():
    assert _sugerir(prioridade=Prioridade.vermelho, espera_min=120) == []
    assert _sugerir(prioridade=Prioridade.laranja, espera_min=120) == []


def test_exame_ja_pedido_nao_volta_a_sugerir():
    assert _sugerir(espera_min=60, pedidos=["malaria"]) == []


def test_sintoma_sem_exame_configurado_nao_sugere():
    assert _sugerir(sintomas=("tosse",), espera_min=120) == []


def test_sem_estimativa_nao_sugere():
    agora = relogio.agora()
    assert (
        adiantar.sugerir(
            prioridade=Prioridade.verde,
            sintomas=["febre"],
            hora_estimada=None,
            agora=agora,
            exames_config=EXAMES,
        )
        == []
    )


def test_config_real_tem_malaria():
    exames = adiantar.carregar_exames()
    assert exames["malaria"] == {
        "nome": "Teste de malaria",
        "sintoma": "febre",
        "duracao_min": 20,
        "margem_min": 5,
    }
