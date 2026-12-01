"""Human-friendly rendering of reports using Rich."""

from __future__ import annotations

from rich.console import Console
from rich.markup import escape
from rich.table import Table

from envguard.checker import Issue, Level, Report
from envguard.diff import EnvDiff

_LEVEL_STYLE = {Level.ERROR: "bold red", Level.WARNING: "yellow"}


def _issue_table(issues: list[Issue]) -> Table:
    table = Table(show_header=True, header_style="bold", box=None, pad_edge=False)
    table.add_column("line", justify="right", style="dim")
    table.add_column("level")
    table.add_column("key", style="cyan")
    table.add_column("code", style="dim")
    table.add_column("message")
    for issue in issues:
        table.add_row(
            str(issue.line) if issue.line else "-",
            f"[{_LEVEL_STYLE[issue.level]}]{issue.level}[/]",
            escape(issue.key),
            issue.code,
            escape(issue.message),
        )
    return table


def render_report(console: Console, report: Report, *, strict: bool = False) -> None:
    if report.issues:
        console.print(f"[bold]{report.source}[/]")
        console.print(_issue_table(report.issues))
        console.print()
    errors, warnings = len(report.errors), len(report.warnings)
    summary = f"{report.checked} checked, {errors} error(s), {warnings} warning(s)"
    if report.ok(strict):
        console.print(f"[bold green]OK[/] {report.source}: {summary}")
    else:
        console.print(f"[bold red]FAIL[/] {report.source}: {summary}")


def render_scan(console: Console, source: str, issues: list[Issue]) -> None:
    if not issues:
        console.print(f"[bold green]OK[/] {source}: no likely secrets found")
        return
    console.print(f"[bold]{source}[/]")
    console.print(_issue_table(issues))
    console.print()
    console.print(f"[bold yellow]WARN[/] {source}: {len(issues)} likely secret(s) found")


def render_diff(console: Console, result: EnvDiff, *, show_changed: bool = False) -> None:
    console.print(f"[bold]{result.left}[/] vs [bold]{result.right}[/]")
    for key in result.missing:
        console.print(f"  [red]- {key}[/]  missing from {result.left}")
    for key in result.extra:
        console.print(f"  [green]+ {key}[/]  only in {result.left}")
    if show_changed:
        for key in result.changed:
            console.print(f"  [yellow]~ {key}[/]  value differs")
    status = "[bold green]in sync[/]" if result.in_sync else "[bold red]out of sync[/]"
    console.print(
        f"{status}: {len(result.missing)} missing, {len(result.extra)} extra, "
        f"{result.common} shared ({len(result.changed)} with different values)"
    )
