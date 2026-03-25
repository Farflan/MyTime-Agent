import json
import os
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "target-agent"
CONFIG_FILE = CONFIG_DIR / "config.json"


def load_config() -> dict:
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE) as f:
            return json.load(f)
    return {}


def save_config(config: dict):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)
    os.chmod(CONFIG_FILE, 0o600)  # owner read/write only


def setup():
    from rich.prompt import Prompt
    from rich.console import Console
    console = Console()

    console.print("\n[bold red]🎯 Target Schedule Agent — Setup[/bold red]\n")
    config = load_config()

    config["employee_number"] = Prompt.ask(
        "Employee number", default=config.get("employee_number", ""))
    config["password"] = Prompt.ask(
        "MyTime password", password=True)
    config["anthropic_api_key"] = Prompt.ask(
        "Anthropic API key [dim](for 'ask' command — leave blank to skip)[/dim]",
        default=config.get("anthropic_api_key", ""))

    save_config(config)
    console.print("\n[green]✓ Config saved to ~/.config/target-agent/config.json[/green]")
    console.print("[dim]Run 'target sync' to fetch your schedule.[/dim]\n")
