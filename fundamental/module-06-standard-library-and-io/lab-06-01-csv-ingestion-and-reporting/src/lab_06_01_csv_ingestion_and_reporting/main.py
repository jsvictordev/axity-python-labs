"""Command-line entry point for CSV extraction and reporting."""

import argparse
import logging
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from uuid import uuid4

from .config import load_settings
from .contracts import DuplicatePolicy, SalesError, Status, ValidationMode
from .json_exporter import publish_json
from .observability import LOGGER_NAME, configure_logging
from .paths import discover, output_path, scoped
from .pipeline import process


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Ingest CSV sales and publish JSON reports."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path.cwd(),
        help="Authorized workspace (default: current directory)",
    )
    parser.add_argument(
        "--config", help="Application YAML or JSON relative to the workspace"
    )
    parser.add_argument(
        "--logging-config",
        help="Logging defaults YAML or JSON relative to the workspace",
    )
    parser.add_argument("--input-dir")
    parser.add_argument("--output-dir")
    parser.add_argument(
        "--log-level", choices=("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
    )
    parser.add_argument("--mode", choices=list(ValidationMode))
    parser.add_argument("--duplicate-policy", choices=list(DuplicatePolicy))
    parser.add_argument(
        "--overwrite", action=argparse.BooleanOptionalAction, default=None
    )
    return parser


def _load_path(root: Path, name: str | None, default: str) -> Path | None:
    suffixes = (".yaml", ".yml", ".json")
    if name is not None:
        return scoped(root, name, suffixes)
    candidate = scoped(root, default, suffixes)
    return candidate if candidate.exists() else None


def main(argv: Sequence[str] | None = None) -> int:
    """Return 0 for successful or partial runs and 1 for expected failures."""
    args = _parser().parse_args(argv)
    logger = logging.getLogger(LOGGER_NAME)
    initialized = False
    execution_id = str(uuid4())
    try:
        root = args.root.resolve(strict=True)
        if not root.is_dir():
            raise SalesError("Workspace must be a directory.")
        config_file = _load_path(root, args.config, "config/application.yaml")
        log_file = _load_path(root, args.logging_config, "config/logging.yaml")
        settings = load_settings(
            config_file,
            log_path=log_file,
            environment=os.environ,
            overrides={
                name: {key: value for key, value in fields.items() if value is not None}
                for name, fields in {
                    "input": {"directory": args.input_dir},
                    "output": {
                        "directory": args.output_dir,
                        "overwrite": args.overwrite,
                    },
                    "processing": {
                        "validation_mode": args.mode,
                        "duplicate_policy": args.duplicate_policy,
                    },
                    "logging": {"level": args.log_level},
                }.items()
            },
        )
        logger = configure_logging(settings.logging, root)
        initialized = True
        files = discover(
            root,
            settings.input.directory,
            settings.input.pattern,
            settings.input.recursive,
        )
        if not files:
            raise SalesError("No CSV input files matched.")
        outputs = (
            output_path(
                root,
                settings.output.directory,
                settings.output.report_filename,
                ".json",
            ),
            output_path(
                root,
                settings.output.directory,
                settings.output.rejected_filename,
                ".json",
            ),
        )
        if any(
            target.exists() and target.samefile(source)
            for target in outputs
            for source in (*files, config_file, log_file)
            if source is not None
        ):
            raise SalesError("Output would replace an input or configuration file.")
        run = process(files, root, settings, logger, id_factory=lambda: execution_id)
        failed = run.result.status is Status.FAILED
        if not (
            failed and settings.processing.validation_mode is ValidationMode.STRICT
        ):
            publish_json(
                {
                    outputs[0]: run.report,
                    outputs[1]: {
                        "execution_id": run.result.execution_id,
                        "records": run.rejects,
                    },
                },
                overwrite=settings.output.overwrite,
                pretty=settings.output.pretty_print,
            )
            logger.info(
                "Reports published",
                extra={
                    "event": "reports_published",
                    "execution_id": run.result.execution_id,
                },
            )
        logger.log(
            logging.ERROR if failed else logging.INFO,
            "Sales run completed",
            extra={"event": "run_status", "execution_id": run.result.execution_id},
        )
        print(
            f"{run.result.status}: {run.result.execution_id} "
            f"({run.result.total_records} records)"
        )
        return int(failed)
    except (SalesError, OSError) as error:
        logger.log(
            logging.ERROR if initialized else logging.CRITICAL,
            "Sales pipeline could not complete: %s",
            error,
            extra={"event": "run_error", "execution_id": execution_id},
        )
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
