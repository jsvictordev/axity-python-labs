from lab_03_01_retry_decorator.exceptions import (
    PermanentServiceError,
    TransientServiceError,
)

VALID_SCENARIOS = (
    "success",
    "transient",
    "permanent",
    "unavailable",
)


def create_simulated_service(
    *,
    scenario="success",
    failures_before_success=2,
):
    """Create a simulated service with configurable failures."""

    if scenario not in VALID_SCENARIOS:
        raise ValueError(f"Invalid scenario: {scenario}")

    if type(failures_before_success) is not int or failures_before_success < 0:
        raise ValueError("failures_before_success must be " "a non-negative integer.")

    attempts = 0

    def fetch_data(resource_id):
        """Simulate fetching a resource from an external service."""

        nonlocal attempts

        attempts += 1

        print(f"[Service] Attempt {attempts} " f"for resource {resource_id}")

        match scenario:
            case "permanent":
                raise PermanentServiceError("The request cannot be processed.")

            case "unavailable":
                raise TransientServiceError("The service is unavailable.")

            case "transient":
                if attempts <= failures_before_success:
                    raise TransientServiceError("Temporary service failure.")

        return {
            "resource_id": resource_id,
            "status": "success",
            "attempts": attempts,
            "data": {"message": "Resource retrieved successfully."},
        }

    return fetch_data
