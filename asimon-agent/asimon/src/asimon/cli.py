from pathlib import Path

import click
import uvicorn

from asimon.ctf.demo_target import DemoTarget, demo_scenarios
from asimon.ctf.smoke import format_smoke_result, run_all_demo_scenarios, run_demo_scenario, run_local_smoke
from asimon.server import db


@click.group()
def main():
    """Asimon - OODA-driven autonomous Web CTF solving agent."""


@main.command()
@click.option("--host", default="127.0.0.1", show_default=True, help="Bind host")
@click.option("--port", default=8000, show_default=True, help="Bind port")
@click.option(
    "--db-path",
    type=click.Path(),
    default=str(db.DEFAULT_DB),
    show_default=True,
    help="SQLite database path",
)
@click.option("--log-level", default="info", show_default=True, help="Uvicorn log level")
@click.option("--access-log/--no-access-log", default=True, show_default=True, help="Enable Uvicorn access log")
def serve(host: str, port: int, db_path: str, log_level: str, access_log: bool):
    """Start the Asimon API server."""
    db.configure(Path(db_path))
    from asimon.server.app import app

    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level=log_level.lower(),
        access_log=access_log,
    )


@main.command()
@click.option(
    "--config",
    "config_path",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
    help="Dispatcher config path",
)
@click.option("--once", is_flag=True, help="Run one scheduling iteration and exit")
@click.option(
    "--startup-healthcheck-only",
    is_flag=True,
    help="Run startup worker healthchecks and exit",
)
@click.option("--log-level", default="INFO", show_default=True, help="Log level")
def dispatch(config_path: Path, once: bool, startup_healthcheck_only: bool, log_level: str):
    """Run the Asimon dispatcher."""
    from asimon.dispatcher.logging import configure_logging
    from asimon.dispatcher.scheduler.loop import DispatcherLoop

    configure_logging(log_level, bare=startup_healthcheck_only)
    loop = DispatcherLoop(config_path)
    try:
        if startup_healthcheck_only:
            loop.run_startup_healthchecks_only()
            return
        loop.run(once=once)
    except RuntimeError as exc:
        raise click.ClickException(str(exc)) from exc


@main.command("ctf-smoke")
@click.option(
    "--db-path",
    type=click.Path(dir_okay=False, path_type=Path),
    default=None,
    help="Optional SQLite database path. Defaults to a temporary database.",
)
@click.option(
    "--writeup-path",
    type=click.Path(dir_okay=False, path_type=Path),
    default=None,
    help="Optional path to write the generated Markdown writeup.",
)
def ctf_smoke(db_path: Path | None, writeup_path: Path | None):
    """Run the local Web CTF smoke validation flow."""
    try:
        result = run_local_smoke(db_path)
    except RuntimeError as exc:
        raise click.ClickException(str(exc)) from exc

    if writeup_path is not None:
        writeup_path.parent.mkdir(parents=True, exist_ok=True)
        writeup_path.write_text(result.writeup, encoding="utf-8")
    click.echo(format_smoke_result(result))


@main.command("ctf-scenarios")
@click.option(
    "--scenario",
    "scenario_id",
    type=click.Choice(tuple(demo_scenarios().keys())),
    default=None,
    help="Run one demo scenario. Defaults to all scenarios.",
)
@click.option("--summary", is_flag=True, help="Print compact scenario results without writeups.")
def ctf_scenarios(scenario_id: str | None, summary: bool):
    """Run the built-in multi-scenario Web CTF validation set."""
    try:
        results = [run_demo_scenario(scenario_id)] if scenario_id else run_all_demo_scenarios()
    except RuntimeError as exc:
        raise click.ClickException(str(exc)) from exc

    for index, result in enumerate(results):
        if index:
            click.echo("")
        if summary:
            click.echo(f"scenario={result.scenario_id}")
            click.echo(f"visited={','.join(result.visited_targets)}")
            click.echo(f"flag={result.flag}")
        else:
            click.echo(format_smoke_result(result))


@main.command("ctf-target")
@click.option(
    "--scenario",
    "scenario_id",
    type=click.Choice(tuple(demo_scenarios().keys())),
    default="direct",
    show_default=True,
    help="Built-in demo target scenario.",
)
@click.option("--host", default="127.0.0.1", show_default=True, help="Bind host")
@click.option("--port", default=8766, show_default=True, help="Bind port")
def ctf_target(scenario_id: str, host: str, port: int):
    """Serve one built-in local Web CTF target until interrupted."""
    scenario = demo_scenarios()[scenario_id]
    try:
        with DemoTarget(host=host, port=port, scenario=scenario) as target:
            click.echo(f"scenario={scenario_id}", flush=True)
            click.echo(f"target={target.base_url}", flush=True)
            click.echo(f"flag_path={scenario.flag_path}", flush=True)
            click.echo("Press Ctrl+C to stop.", flush=True)
            import time

            while True:
                time.sleep(3600)
    except KeyboardInterrupt:
        click.echo("Stopped.")


if __name__ == "__main__":
    main()
