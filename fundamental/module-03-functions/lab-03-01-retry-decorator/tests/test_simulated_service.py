import pytest

from lab_03_01_retry_decorator.exceptions import (
    PermanentServiceError,
    TransientServiceError,
)
from lab_03_01_retry_decorator.simulated_service import create_simulated_service


def test_successful_service():
    service = create_simulated_service(
        scenario="success",
    )

    result = service(1001)

    assert result["resource_id"] == 1001
    assert result["status"] == "success"
    assert result["attempts"] == 1

    assert result["data"]["message"] == ("Resource retrieved successfully.")


def test_transient_service_recovers():
    service = create_simulated_service(
        scenario="transient",
        failures_before_success=2,
    )

    with pytest.raises(TransientServiceError):
        service(1001)

    with pytest.raises(TransientServiceError):
        service(1001)

    result = service(1001)

    assert result["status"] == "success"
    assert result["attempts"] == 3


def test_transient_service_without_failures():
    service = create_simulated_service(
        scenario="transient",
        failures_before_success=0,
    )

    result = service(1001)

    assert result["attempts"] == 1


def test_permanent_service_failure():
    service = create_simulated_service(
        scenario="permanent",
    )

    with pytest.raises(PermanentServiceError):
        service(1001)


def test_unavailable_service():
    service = create_simulated_service(
        scenario="unavailable",
    )

    for _ in range(5):
        with pytest.raises(TransientServiceError):
            service(1001)


def test_independent_service_instances():
    service_a = create_simulated_service()
    service_b = create_simulated_service()

    assert service_a(1001)["attempts"] == 1
    assert service_a(1002)["attempts"] == 2
    assert service_b(1003)["attempts"] == 1


def test_service_preserves_state():
    service = create_simulated_service()

    assert service(1001)["attempts"] == 1
    assert service(1002)["attempts"] == 2
    assert service(1003)["attempts"] == 3


def test_service_prints_attempt(capsys):
    service = create_simulated_service()

    service(1001)

    output = capsys.readouterr().out

    assert "[Service] Attempt 1" in output
    assert "resource 1001" in output


@pytest.mark.parametrize(
    "scenario",
    ["unknown", "", None, 123],
)
def test_invalid_service_scenario(scenario):
    with pytest.raises(ValueError, match="Invalid scenario"):
        create_simulated_service(
            scenario=scenario,
        )


@pytest.mark.parametrize(
    "failures",
    [-1, True, 2.5, "2", None],
)
def test_invalid_failures_before_success(failures):
    with pytest.raises(ValueError):
        create_simulated_service(
            failures_before_success=failures,
        )
