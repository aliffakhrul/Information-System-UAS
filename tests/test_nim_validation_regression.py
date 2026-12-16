import pytest
from app.services.individual_experiment_service import parameters_for


def test_assignment_example():
    result = parameters_for("230605110123")
    assert result["weights"] == [1, 2, 3, 4, 4]
    assert result["split"] == "80:20"
    assert result["random_state"] == 123


@pytest.mark.parametrize("nim", ["", "123", "1234567890123", "12345678901A",
                                "１２３４５６７８９０１２", "12345678901²", None])
def test_reject_invalid_nim(nim):
    with pytest.raises(ValueError, match="12 digit"):
        parameters_for(nim)
