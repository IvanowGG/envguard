"""Command-line interface for envguard."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from envguard import __version__
from envguard.checker import check, scan
from envguard.diff import diff as diff_envs
from envguard.dotenv import DotenvError, Entry, EnvFile, load
from envguard.example import render_example
from envguard.infer import generate_schema
from envguard.output import render_diff, render_report, render_scan
from envguard.sarif import to_sarif
from envguard.schema import Schema, SchemaError, load_schema

# Exit codes
EXIT_OK = 0
EXIT_FAIL = 1
EXIT_USAGE = 2

app = typer.Typer(
    name="envguard",
    help="Validate .env files against a typed schema so bad config fails early.",
    no_args_is_help=True,
    add_completion=False,
    rich_markup_mode="rich",
)

# Rich falls back to the legacy Win32 console API when output is piped on Windows,
# which drops colors even with FORCE_COLOR set; ANSI is the right choice for pipes.
_PIPED = not sys.stdout.isatty()
console = Console(highlight=False, legacy_windows=False if _PIPED else None)
err_console = Console(stderr=True, highlight=False, legacy_windows=False if _PIPED else None)

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]


def _version_callback(value: bool) -> None:
    if value:
        console.print(f"envguard {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            "-V",
            callback=_version_callback,
            is_eager=True,
            help="Show the version and exit.",
        ),
    ] = False,
) -> None:
    """Validate .env files against a typed schema so bad config fails early."""


def _fail(message: str) -> typer.Exit:
    err_console.print(f"[bold red]error:[/] {message}")
    return typer.Exit(EXIT_USAGE)


def _load_env(path: Path, interpolate: bool = True) -> EnvFile:
    try:
        return load(path, interpolate=interpolate)
    except FileNotFoundError:
        raise _fail(f"env file not found: {path}") from None
    except DotenvError as exc:
        raise _fail(str(exc)) from None


def _load_schema(path: Path) -> Schema:
    try:
        return load_schema(path)
    except FileNotFoundError:
        raise _fail(f"schema not found: {path} (create one with `envguard init`)") from None
    except SchemaError as exc:
        raise _fail(f"invalid schema: {exc}") from None


def _write_output(text: str, output: Path, force: bool) -> bool:
    """Write ``text`` to ``output`` ('-' means stdout). Returns True if a file was written."""
    if str(output) == "-":
        print(text, end="")
        return False
    if output.exists() and not force:
        raise _fail(f"{output} already exists (use --force to overwrite)")
    output.write_text(text, encoding="utf-8")
    return True


def _os_env() -> EnvFile:
    entries = [Entry(k, v, 0) for k, v in sorted(os.environ.items())]
    return EnvFile(entries, path="<environment>")


def _emit_json(data: object) -> None:
    # Plain print: Rich would wrap long lines and break the JSON.
    print(json.dumps(data, indent=2))


@app.command("check")
def check_cmd(
    env_file: Annotated[Path, typer.Argument(help="The .env file to validate.")] = Path(".env"),
    schema_path: Annotated[
        Path, typer.Option("--schema", "-s", help="Schema file to validate against.")
    ] = Path("env.schema.toml"),
    os_env: Annotated[
        bool, typer.Option("--os-env", help="Validate the current process environment instead.")
    ] = False,
    strict: Annotated[bool, typer.Option("--strict", help="Treat warnings as errors.")] = False,
    no_secrets: Annotated[
        bool, typer.Option("--no-secrets", help="Skip the leaked-secret scan.")
    ] = False,
    no_interpolate: Annotated[
        bool, typer.Option("--no-interpolate", help="Do not expand ${VAR} references.")
    ] = False,
    as_json: JsonOpt = False,
    sarif: Annotated[
        Path | None,
        typer.Option("--sarif", help="Also write findings as SARIF 2.1.0 (for code scanning)."),
    ] = None,
) -> None:
    """Validate an env file against a schema. Exits 1 when validation fails."""
    schema = _load_schema(schema_path)
    env = _os_env() if os_env else _load_env(env_file, not no_interpolate)
    if os_env:
        # Only the declared variables matter when looking at a whole process environment.
        env = EnvFile([e for e in env.entries if e.key in schema], env.path)

    report = check(env, schema, scan_secrets=not no_secrets and not os_env)
    if sarif is not None:
        sarif.write_text(json.dumps(to_sarif([report]), indent=2) + "\n", encoding="utf-8")
    if as_json:
        _emit_json(report.to_dict(strict))
    else:
        render_report(console, report, strict=strict)
    raise typer.Exit(EXIT_OK if report.ok(strict) else EXIT_FAIL)


@app.command("init")
def init_cmd(
    env_file: Annotated[Path, typer.Argument(help="The .env file to learn from.")] = Path(".env"),
    output: Annotated[
        Path, typer.Option("--output", "-o", help="Where to write the schema ('-' for stdout).")
    ] = Path("env.schema.toml"),
    defaults: Annotated[
        bool, typer.Option("--defaults", help="Record current non-secret values as defaults.")
    ] = False,
    force: Annotated[
        bool, typer.Option("--force", "-f", help="Overwrite an existing schema.")
    ] = False,
) -> None:
    """Write a starter schema inferred from an existing env file."""
    env = _load_env(env_file)
    text = generate_schema(env, with_defaults=defaults)
    if _write_output(text, output, force):
        console.print(f"[green]Wrote[/] {output} with {len(env.names())} variable(s)")


@app.command("example")
def example_cmd(
    schema_path: Annotated[
        Path, typer.Option("--schema", "-s", help="Schema file to document.")
    ] = Path("env.schema.toml"),
    output: Annotated[
        Path, typer.Option("--output", "-o", help="Where to write it ('-' for stdout).")
    ] = Path(".env.example"),
    force: Annotated[
        bool, typer.Option("--force", "-f", help="Overwrite an existing file.")
    ] = False,
) -> None:
    """Generate a documented .env.example from the schema."""
    schema = _load_schema(schema_path)
    if _write_output(render_example(schema), output, force):
        console.print(f"[green]Wrote[/] {output} with {len(schema.vars)} variable(s)")


@app.command("diff")
def diff_cmd(
    left: Annotated[Path, typer.Argument(help="Usually your local .env.")],
    right: Annotated[Path, typer.Argument(help="Usually the committed .env.example.")],
    values: Annotated[
        bool, typer.Option("--values", help="Also list keys whose values differ.")
    ] = False,
    as_json: JsonOpt = False,
) -> None:
    """Show keys missing from or extra in LEFT compared to RIGHT. Exits 1 when out of sync."""
    result = diff_envs(_load_env(left), _load_env(right))
    if as_json:
        _emit_json(result.to_dict())
    else:
        render_diff(console, result, show_changed=values)
    raise typer.Exit(EXIT_OK if result.in_sync else EXIT_FAIL)


@app.command("scan")
def scan_cmd(
    env_files: Annotated[list[Path], typer.Argument(help="One or more env files to scan.")],
    as_json: JsonOpt = False,
) -> None:
    """Look for values that look like real credentials. Exits 1 if any are found."""
    found = 0
    results = []
    for path in env_files:
        issues = scan(_load_env(path))
        found += len(issues)
        if as_json:
            results.append({"source": str(path), "issues": [i.to_dict() for i in issues]})
        else:
            render_scan(console, str(path), issues)
    if as_json:
        _emit_json({"ok": found == 0, "found": found, "files": results})
    raise typer.Exit(EXIT_OK if found == 0 else EXIT_FAIL)
