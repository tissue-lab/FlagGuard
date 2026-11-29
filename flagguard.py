import argparse
import difflib
import os
import re
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm
from rich.syntax import Syntax
from rich.table import Table

from agent import generate_cleanup_code, plan_experiment
from flagsmith_client import FlagsmithAdminClient

console = Console()
IGNORE_DIRS = {".git", ".venv", "__pycache__", "node_modules"}
FLAG_PATTERNS = [
    r'get_experiment_flag\(\s*["\']([a-zA-Z0-9_\-]+)["\']',
    r'get_flag\(\s*["\']([a-zA-Z0-9_\-]+)["\']',
    r'has_feature\(\s*["\']([a-zA-Z0-9_\-]+)["\']',
    r'useExperiment\(\s*["\']([a-zA-Z0-9_\-]+)["\']',
]


def scan_codebase(root_dir: str) -> dict[str, list[str]]:
    """Finds all Flagsmith flag names referenced in code files."""
    found: dict[str, list[str]] = {}
    for dirpath, dirnames, filenames in os.walk(root_dir):
        dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS]
        for fname in filenames:
            if not fname.endswith((".py", ".js", ".ts", ".tsx")):
                continue
            fpath = os.path.join(dirpath, fname)
            with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            for pattern in FLAG_PATTERNS:
                for match in re.findall(pattern, content):
                    found.setdefault(match, [])
                    if fpath not in found[match]:
                        found[match].append(fpath)
    return found


def cmd_plan(args):
    console.print(f"[bold cyan]Drafting experiment plan for:[/bold cyan] {args.prompt}\n")
    plan = plan_experiment(args.prompt)

    summary = (
        f"[bold]Flag Name:[/bold] {plan['name']}\n"
        f"[bold]Hypothesis:[/bold] {plan['hypothesis']}\n"
        f"[bold]Control Value:[/bold] {plan['control_value']}\n"
        f"[bold]Variations:[/bold] {plan['variations']}\n"
        f"[bold]Suggested Metric Event:[/bold] {plan['suggested_metric']}"
    )
    console.print(Panel(summary, title="Proposed Flagsmith Configuration", border_style="cyan"))

    if not Confirm.ask("[bold yellow]Approve and create this flag in Flagsmith?[/bold yellow]", default=False):
        console.print("[red]Cancelled. No changes made to Flagsmith.[/red]")
        return

    client = FlagsmithAdminClient()
    created = client.create_multivariate_feature(
        name=plan["name"],
        description=f"{plan['description']} | Hypothesis: {plan['hypothesis']}",
        control_value=plan["control_value"],
        variations=plan["variations"],
    )
    console.print(f"[bold green]Created flag '{created['name']}' (ID: {created['id']}) in Flagsmith![/bold green]")


def cmd_audit(args):
    client = FlagsmithAdminClient()
    remote_flags = {f["name"]: f for f in client.list_features() if not f.get("is_archived")}
    local_refs = scan_codebase(args.path)

    table = Table(title=f"FlagGuard Audit: {args.path}")
    table.add_column("Flag Name", style="bold")
    table.add_column("Status")
    table.add_column("Details")

    all_names = sorted(set(remote_flags.keys()) | set(local_refs.keys()))
    for name in all_names:
        in_remote = name in remote_flags
        in_local = name in local_refs
        if in_remote and in_local:
            table.add_row(name, "[green]ACTIVE[/green]", f"Used in: {', '.join(local_refs[name])}")
        elif in_remote and not in_local:
            table.add_row(name, "[yellow]STALE (Cleanup Candidate)[/yellow]", "Exists in Flagsmith, 0 code references")
        else:
            table.add_row(name, "[red]GHOST (Missing in Flagsmith)[/red]", f"Referenced in: {', '.join(local_refs[name])}")

    console.print(table)


def cmd_cleanup(args):
    local_refs = scan_codebase(args.path)
    files = local_refs.get(args.flag_name, [])
    if not files:
        console.print(f"[yellow]No code references found for '{args.flag_name}' in {args.path}.[/yellow]")
        return

    for fpath in files:
        with open(fpath, "r", encoding="utf-8") as f:
            original = f.read()

        console.print(f"\n[bold cyan]Generating cleanup diff for {fpath}...[/bold cyan]")
        updated = generate_cleanup_code(original, args.flag_name, args.winner)

        diff = "\n".join(
            difflib.unified_diff(
                original.splitlines(),
                updated.splitlines(),
                fromfile=f"a/{fpath}",
                tofile=f"b/{fpath}",
                lineterm="",
            )
        )
        console.print(Panel(Syntax(diff or "(No changes)", "diff", theme="monokai"), title=f"Proposed Diff: {fpath}"))

        if Confirm.ask(f"[bold yellow]Apply this refactor to {fpath}?[/bold yellow]", default=False):
            with open(fpath, "w", encoding="utf-8") as f:
                f.write(updated)
            console.print(f"[green]Updated {fpath}[/green]")
        else:
            console.print(f"[red]Skipped {fpath}[/red]")

    # Optional human-approved archive in Flagsmith
    client = FlagsmithAdminClient()
    matches = [f for f in client.list_features() if f["name"] == args.flag_name and not f.get("is_archived")]
    if matches:
        fid = matches[0]["id"]
        if Confirm.ask(f"[bold yellow]Archive '{args.flag_name}' (ID: {fid}) in Flagsmith?[/bold yellow]", default=False):
            client.archive_feature(fid)
            console.print(f"[bold green]Archived '{args.flag_name}' in Flagsmith.[/bold green]")


def main():
    parser = argparse.ArgumentParser(description="FlagGuard: AI Agent for Safe Flagsmith Lifecycle Management")
    sub = parser.add_subparsers(dest="command", required=True)

    p_plan = sub.add_parser("plan", help="Draft and create a multivariate flag from natural language")
    p_plan.add_argument("prompt", help="Plain-English description of the experiment")
    p_plan.set_defaults(func=cmd_plan)

    p_audit = sub.add_parser("audit", help="Detect stale and ghost flags between Flagsmith and local code")
    p_audit.add_argument("path", nargs="?", default="demo_app", help="Folder to scan")
    p_audit.set_defaults(func=cmd_audit)

    p_clean = sub.add_parser("cleanup", help="Remove flag branches for a winning variant and archive in Flagsmith")
    p_clean.add_argument("flag_name", help="Name of the Flagsmith flag to clean up")
    p_clean.add_argument("--winner", required=True, help="Winning variant value to keep permanently")
    p_clean.add_argument("--path", default="demo_app", help="Folder to refactor")
    p_clean.set_defaults(func=cmd_cleanup)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()