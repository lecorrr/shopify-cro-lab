"""The audit as a page of the desk, and as a file for the client."""

from __future__ import annotations

from base64 import b64encode
from collections.abc import Sequence
from dataclasses import dataclass

from psycopg import Connection

from crolab.audit_folder import AuditFolder
from crolab.config import Desk
from crolab.core.audit import Audit, Idea, build_audit
from crolab.core.trials import HOPED_FOR
from crolab.db.hits import count_paths
from crolab.db.orders import OrdersRead, count_orders, find_orders_read
from crolab.db.snapshot import at_one_moment
from crolab.folders import Picture
from crolab.web import words
from crolab.web.figures import Scale, scale_for
from crolab.web.render import Link, environment


@dataclass(frozen=True, slots=True)
class AuditReport:
    shop: str
    audit: Audit
    folder: AuditFolder
    read: OrdersRead | None
    note: str | None = None


def load_audit(connection: Connection, desk: Desk, folder: AuditFolder) -> AuditReport:
    period = desk.baseline
    with at_one_moment(connection):
        paths = count_paths(connection, period)
        orders = count_orders(connection, period)
        read = find_orders_read(connection)
    audit = build_audit(period, folder.facts, folder.findings, paths, orders)
    return AuditReport(desk.shop_name, audit, folder, read, desk.note)


def render_audit(report: AuditReport, *, nav: Sequence[Link] = (), style: str | None = None) -> str:
    """With `style` the page needs nothing but itself, and can be sent as a file."""
    pictures = {
        name: (_embedded(picture) if style else f"/audit/pictures/{picture.path.name}", picture)
        for name, picture in report.folder.pictures.items()
    }
    return environment.get_template("audit.html").render(
        nav=nav,
        style=style,
        report=report,
        audit=report.audit,
        pictures=pictures,
        of_gains=Scale(0, max((_orders(idea) for idea in report.audit.ideas), default=0) or 1),
        scale_of=lambda *rates: scale_for(rates, step=0.05),
        did=words.GOT_THIS_FAR,
        to_do=words.TO_DO,
        groups=words.GROUPS,
        hoped_for=HOPED_FOR,
    )


def _orders(idea: Idea) -> float:
    return idea.gain.orders if idea.gain else 0


def _embedded(picture: Picture) -> str:
    return f"data:image/jpeg;base64,{b64encode(picture.path.read_bytes()).decode()}"
