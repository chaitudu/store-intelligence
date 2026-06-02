"""Terminal dashboard polling Intelligence API — Part E bonus."""

import os
import sys
import time

import httpx
from rich.console import Console
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.table import Table


def fetch(base_url: str, path: str) -> dict:
    r = httpx.get(f"{base_url.rstrip('/')}{path}", timeout=10.0)
    r.raise_for_status()
    return r.json()


def build_table(title: str, data: dict) -> Panel:
    table = Table(show_header=False, expand=True)
    for k, v in data.items():
        if isinstance(v, float):
            v = f"{v:.4f}"
        table.add_row(str(k), str(v))
    return Panel(table, title=title, border_style="cyan")


def main() -> None:
    base = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000")
    store_id = os.environ.get("STORE_ID", "STORE_BLR_002")
    refresh = float(os.environ.get("REFRESH_SECONDS", "2"))
    console = Console()

    layout = Layout()
    layout.split_column(
        Layout(name="header", size=3),
        Layout(name="body"),
        Layout(name="footer", size=3),
    )

    with Live(layout, console=console, refresh_per_second=4) as live:
        while True:
            try:
                health = fetch(base, "/health")
                metrics = fetch(base, f"/stores/{store_id}/metrics")
                funnel = fetch(base, f"/stores/{store_id}/funnel")
                anomalies = fetch(base, f"/stores/{store_id}/anomalies")

                layout["header"].update(
                    Panel(
                        f"[bold]Store Intelligence[/] — {store_id} | API: {base}",
                        style="green",
                    )
                )
                body = Layout()
                body.split_row(
                    Layout(build_table("Metrics", metrics)),
                    Layout(
                        Panel(
                            "\n".join(
                                f"{s['stage']}: {s['count']} (drop {s['drop_off_pct']}%)"
                                for s in funnel.get("stages", [])
                            )
                            or "No funnel data",
                            title="Funnel",
                        )
                    ),
                    Layout(
                        Panel(
                            "\n".join(
                                f"[{a['severity']}] {a['anomaly_type']}: {a['message']}"
                                for a in anomalies.get("anomalies", [])[:5]
                            )
                            or "No anomalies",
                            title="Anomalies",
                        ),
                    ),
                )
                layout["body"].update(body)
                layout["footer"].update(
                    Panel(
                        f"Health: {health.get('status')} | "
                        f"Visitors: {metrics.get('unique_visitors_excluding_staff')} | "
                        f"Conversion: {metrics.get('conversion_rate')}",
                    )
                )
            except Exception as exc:
                layout["footer"].update(Panel(f"[red]Error: {exc}[/]", title="Connection"))
            time.sleep(refresh)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
