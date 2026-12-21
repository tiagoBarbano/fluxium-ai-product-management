import pytest
from pydantic import ValidationError

from app.config.settings import Settings
from app.features.readiness.domain.entities import DIMENSION_WEIGHTS


def test_readiness_defaults():
    settings = Settings(_env_file=None)

    assert settings.readiness_min_score == 70.0
    assert settings.effective_readiness_dimension_weights == DIMENSION_WEIGHTS


def test_custom_weights_validas_sao_aceitas():
    weights = {name: 0.125 for name in DIMENSION_WEIGHTS}
    settings = Settings(_env_file=None, readiness_dimension_weights=weights)

    assert settings.effective_readiness_dimension_weights == weights


def test_weights_com_dimensoes_incompletas_sao_rejeitadas():
    weights = dict(DIMENSION_WEIGHTS)
    weights.pop("scope")
    weights["problem"] += 0.15

    with pytest.raises(ValidationError, match="exactly the dimensions"):
        Settings(_env_file=None, readiness_dimension_weights=weights)


def test_weights_fora_do_intervalo_sao_rejeitados():
    weights = dict(DIMENSION_WEIGHTS)
    weights["problem"] = 0.0

    with pytest.raises(ValidationError, match=r"\(0, 1\]"):
        Settings(_env_file=None, readiness_dimension_weights=weights)


def test_weights_que_nao_somam_um_sao_rejeitados():
    weights = dict(DIMENSION_WEIGHTS)
    weights["problem"] = 0.5

    with pytest.raises(ValidationError, match="sum to 1"):
        Settings(_env_file=None, readiness_dimension_weights=weights)


def test_readiness_min_score_fora_do_intervalo_e_rejeitado():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, readiness_min_score=150.0)