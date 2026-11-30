import sys
import time
from pprint import pprint

from lab_03_01_retry_decorator.backoff import calculate_delay
from lab_03_01_retry_decorator.decorators import retry, validate_retry_configuration
from lab_03_01_retry_decorator.exceptions import (
    InvalidRetryConfigurationError,
    ServiceError,
    TransientServiceError,
)
from lab_03_01_retry_decorator.simulated_service import create_simulated_service

DEFAULT_CONFIGURATION = {
    "max_attempts": 4,
    "initial_delay": 1.0,
    "backoff_factor": 2.0,
    "max_delay": 10.0,
    "real_waiting": False,
}


def show_menu(configuration):
    """Display the main application menu."""

    print("\n=====================================")
    print("         AXITY PYTHON LABS")
    print("       Retry Decorator System")
    print("=====================================")

    waiting_mode = "Enabled" if configuration["real_waiting"] else "Disabled"

    print("\nCurrent configuration:")
    print(f"  Max attempts: {configuration['max_attempts']}")
    print(f"  Initial delay: {configuration['initial_delay']} seconds")
    print(f"  Backoff factor: {configuration['backoff_factor']}")
    print(f"  Maximum delay: {configuration['max_delay']} seconds")
    print(f"  Real waiting: {waiting_mode}")

    print("\n1. Successful service")
    print("2. Transient failure")
    print("3. Permanent failure")
    print("4. Unavailable service")
    print("5. Configure retry policy")
    print("6. Show backoff schedule")
    print("7. Toggle real waiting")
    print("0. Exit")


def create_sleep_function(delays, *, real_waiting=False):
    """Create a function that records retry delays."""

    def sleep(delay):
        delays.append(delay)

        print(f"[Retry] Waiting {delay:.2f} seconds")

        if real_waiting:
            time.sleep(delay)

    return sleep


def configure_retry(configuration):
    """Read and validate a new retry configuration."""

    print("\n=== RETRY CONFIGURATION ===")

    try:
        candidate = {
            **configuration,
            "max_attempts": int(input("Maximum attempts: ")),
            "initial_delay": float(input("Initial delay (seconds): ")),
            "backoff_factor": float(input("Backoff factor: ")),
            "max_delay": float(input("Maximum delay (seconds): ")),
        }

        validate_retry_configuration(
            candidate["max_attempts"],
            candidate["initial_delay"],
            candidate["backoff_factor"],
            candidate["max_delay"],
            (TransientServiceError,),
            time.sleep,
        )

    except (ValueError, InvalidRetryConfigurationError) as error:
        print(f"Configuration error: {error}")

        return configuration

    print("Configuration updated successfully.")

    return candidate


def show_backoff_schedule(configuration):
    """Display the calculated retry delay schedule."""

    print("\n=== BACKOFF SCHEDULE ===")

    total_delay = 0

    for attempt in range(1, configuration["max_attempts"]):
        delay = calculate_delay(
            attempt,
            initial_delay=configuration["initial_delay"],
            backoff_factor=configuration["backoff_factor"],
            max_delay=configuration["max_delay"],
        )

        total_delay += delay

        print(f"After attempt {attempt}: " f"{delay:.2f} seconds")

    print(f"Maximum accumulated waiting: " f"{total_delay:.2f} seconds")


def execute_scenario(
    scenario,
    configuration,
    *,
    failures_before_success=2,
):
    """Execute a simulated service using the retry decorator."""

    print(f"\n=== SCENARIO: {scenario.upper()} ===")

    delays = []

    sleep_function = create_sleep_function(
        delays,
        real_waiting=configuration["real_waiting"],
    )

    service = create_simulated_service(
        scenario=scenario,
        failures_before_success=failures_before_success,
    )

    resilient_service = retry(
        max_attempts=configuration["max_attempts"],
        initial_delay=configuration["initial_delay"],
        backoff_factor=configuration["backoff_factor"],
        max_delay=configuration["max_delay"],
        exceptions=(TransientServiceError,),
        sleep_function=sleep_function,
    )(service)

    started_at = time.perf_counter()

    try:
        result = resilient_service(1001)

        print("\n=== RESULT ===")
        pprint(result)

    except ServiceError as error:
        print("\n=== SERVICE ERROR ===")
        print(f"Type: {type(error).__name__}")
        print(f"Message: {error}")

    finally:
        elapsed = time.perf_counter() - started_at

        print("\n=== EXECUTION STATISTICS ===")
        print(f"Total attempts: {len(delays) + 1}")
        print(f"Total retries: {len(delays)}")
        print(f"Retry delays: {delays}")
        print(f"Calculated waiting: {sum(delays):.2f} seconds")
        print(f"Actual elapsed time: {elapsed:.6f} seconds")


def run_menu():
    """Run the interactive retry demonstration."""

    configuration = DEFAULT_CONFIGURATION.copy()

    while True:
        show_menu(configuration)

        option = input("\nSelect an option: ").strip()

        match option:
            case "1":
                execute_scenario(
                    "success",
                    configuration,
                )

            case "2":
                try:
                    failures = int(input("Failures before success: "))

                    if failures < 0:
                        raise ValueError("Failures must be non-negative.")

                    execute_scenario(
                        "transient",
                        configuration,
                        failures_before_success=failures,
                    )

                except ValueError as error:
                    print(f"Invalid input: {error}")

            case "3":
                execute_scenario(
                    "permanent",
                    configuration,
                )

            case "4":
                execute_scenario(
                    "unavailable",
                    configuration,
                )

            case "5":
                configuration = configure_retry(configuration)

            case "6":
                show_backoff_schedule(configuration)

            case "7":
                configuration["real_waiting"] = not configuration["real_waiting"]

                print("Waiting mode updated.")

            case "0":
                print("Goodbye!")
                break

            case _:
                print("Invalid option. Please try again.")


def main():
    """Application entry point."""

    try:
        run_menu()

    except (KeyboardInterrupt, EOFError):
        print("\nApplication interrupted.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
