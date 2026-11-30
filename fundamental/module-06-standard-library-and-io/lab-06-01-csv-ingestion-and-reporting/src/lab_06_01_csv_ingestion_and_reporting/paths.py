"""Resolve file paths within a caller-selected workspace."""

from pathlib import Path

from .contracts import SalesError


def scoped(root: Path, value: str | Path, suffixes: tuple[str, ...] = ()) -> Path:
    """Resolve links and require containment and an allowed extension."""
    try:
        path = (root / value).resolve()
    except RuntimeError as error:
        raise SalesError("Symbolic link could not be resolved.") from error
    if not path.is_relative_to(root):
        raise SalesError("Path escapes the authorized workspace.")
    if suffixes and (
        Path(value).suffix.lower() not in suffixes
        or path.suffix.lower() not in suffixes
    ):
        raise SalesError("File extension is not allowed.")
    return path


def discover(
    root: Path, directory: str, pattern: str, recursive: bool
) -> tuple[Path, ...]:
    """Discover unique CSV files in deterministic relative-name order."""
    base = scoped(root, directory)
    if not base.is_dir():
        raise SalesError("Input directory does not exist.")
    matched = base.rglob(pattern) if recursive else base.glob(pattern)
    return tuple(sorted({scoped(root, p, (".csv",)) for p in matched if p.is_file()}))


def output_path(root: Path, directory: str, filename: str, suffix: str) -> Path:
    """Resolve an output filename without allowing redirected final targets."""
    if Path(filename).name != filename or Path(filename).suffix.lower() != suffix:
        raise SalesError(f"Output filename must be a plain {suffix} filename.")
    path = scoped(root, directory) / filename
    if path.is_symlink():
        raise SalesError("Output file must not be a symbolic link.")
    if path.exists() and not path.is_file():
        raise SalesError("Output path must designate a regular file.")
    return path
