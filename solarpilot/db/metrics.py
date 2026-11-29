"""Numbers for the dashboard (Accueil > Tableau de bord). Read only.

A period is a rolling window of N days ending now, compared with the N days just before it
(30 days against 30 days: never half a month against a full month).
- Nouveaux contacts: customers created in the period.
- Devis: offers made in the period (a second offer to the same customer counts again).
- Signés: customers who reached "Signé" in the period (stage key in the timeline).
- Montant signé: for those customers, the price of their latest offer.
`who`: None = the whole company; a name = the customers of this salesperson ("" = not assigned).
"""
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta

from solarpilot.config import STUCK_DAYS
from solarpilot.core import stages
from solarpilot.db.repositories import CO, NOW_FORMAT, _customer
from solarpilot.models import Customer


@dataclass(frozen=True)
class Period:
    days: int
    end: datetime

    @property
    def start(self) -> datetime:
        return self.end - timedelta(days=self.days)

    def before(self) -> "Period":
        """The period of the same length just before this one."""
        return Period(self.days, self.start)

    def bounds(self) -> tuple[str, str]:
        return self.start.strftime(NOW_FORMAT), self.end.strftime(NOW_FORMAT)


@dataclass(frozen=True)
class Activity:
    contacts: int = 0
    offers: int = 0
    signed: int = 0
    signed_amount: float = 0.0

    @property
    def empty(self) -> bool:
        return not (self.contacts or self.offers or self.signed)


def _filter(who: str | None, source: str | None) -> tuple[str, list]:
    sql, args = "", []
    if who is not None:
        sql, args = sql + " AND c.salesperson=?", args + [who]
    if source is not None:
        sql, args = sql + " AND c.source=?", args + [source]
    return sql, args


def _latest_price(conn: sqlite3.Connection, customer_id: int) -> float:
    row = conn.execute("SELECT price FROM offer WHERE customer_id=? ORDER BY id DESC LIMIT 1",
                       (customer_id,)).fetchone()
    return float(row[0] or 0) if row else 0.0


def activity(conn: sqlite3.Connection, period: Period, who: str | None = None, source: str | None = None,
             company_id: int = CO) -> Activity:
    start, end = period.bounds()
    where, args = _filter(who, source)
    contacts = conn.execute("SELECT COUNT(*) FROM customer c WHERE c.company_id=?"
                            f" AND c.created_at>? AND c.created_at<=?{where}",
                            [company_id, start, end, *args]).fetchone()[0]
    offers = conn.execute("SELECT COUNT(*) FROM offer o JOIN customer c ON c.id=o.customer_id"
                          f" WHERE o.company_id=? AND o.created_at>? AND o.created_at<=?{where}",
                          [company_id, start, end, *args]).fetchone()[0]
    signed = [r[0] for r in conn.execute(
        "SELECT DISTINCT a.customer_id FROM activity a JOIN customer c ON c.id=a.customer_id"
        " WHERE a.company_id=? AND a.kind='stage' AND a.stage='signed'"
        f" AND a.created_at>? AND a.created_at<=?{where}", [company_id, start, end, *args])]
    return Activity(contacts, offers, len(signed), sum(_latest_price(conn, i) for i in signed))


def pipeline(conn: sqlite3.Connection, who: str | None = None, company_id: int = CO) -> list[tuple[str, int]]:
    """Customers at each stage now, in the order of the stages, then lost."""
    where, args = _filter(who, None)
    counts = dict(conn.execute(f"SELECT c.status, COUNT(*) FROM customer c WHERE c.company_id=?{where}"
                               " GROUP BY c.status", [company_id, *args]).fetchall())
    return [(key, counts.get(key, 0)) for key in [*stages.KEYS, "lost"]]


def at_stage(conn: sqlite3.Connection, status: str, who: str | None = None,
             company_id: int = CO) -> tuple[int, float]:
    """Customers at `status` now, and the total of their latest offer prices."""
    where, args = _filter(who, None)
    ids = [r[0] for r in conn.execute(f"SELECT c.id FROM customer c WHERE c.company_id=? AND c.status=?{where}",
                                      [company_id, status, *args])]
    return len(ids), sum(_latest_price(conn, i) for i in ids)


def stuck(conn: sqlite3.Connection, who: str | None = None, company_id: int = CO,
          now: datetime | None = None) -> list[tuple[str, int, list[Customer]]]:
    """Files waiting longer than STUCK_DAYS at their stage: (stage, days, customers, oldest first)."""
    now = now or datetime.now()
    where, args = _filter(who, None)
    out = []
    for key, days in STUCK_DAYS.items():
        limit = (now - timedelta(days=days)).strftime(NOW_FORMAT)
        rows = conn.execute(f"SELECT * FROM customer c WHERE c.company_id=? AND c.status=? AND c.stage_since<=?"
                            f"{where} ORDER BY c.stage_since", [company_id, key, limit, *args])
        out.append((key, days, [_customer(r) for r in rows]))
    return out


def by_source(conn: sqlite3.Connection, period: Period, who: str | None = None,
              company_id: int = CO) -> list[tuple[str, Activity]]:
    """Activity of the period for each source that has some."""
    sources = [r[0] for r in conn.execute("SELECT DISTINCT source FROM customer WHERE company_id=?"
                                          " ORDER BY source", (company_id,))]
    rows = [(s, activity(conn, period, who, s, company_id)) for s in sources]
    return sorted([(s, a) for s, a in rows if not a.empty], key=lambda r: (-r[1].contacts, -r[1].signed))


def by_salesperson(conn: sqlite3.Connection, period: Period, company_id: int = CO) -> list[tuple[str, Activity]]:
    """Activity of the period for each salesperson that has some ("" = not assigned)."""
    names = [r[0] for r in conn.execute("SELECT DISTINCT salesperson FROM customer WHERE company_id=?"
                                        " ORDER BY salesperson", (company_id,))]
    rows = [(n, activity(conn, period, n, None, company_id)) for n in names]
    return sorted([(n, a) for n, a in rows if not a.empty], key=lambda r: (-r[1].signed, -r[1].offers))


def losses(conn: sqlite3.Connection, period: Period, who: str | None = None,
           company_id: int = CO) -> list[tuple[str, int]]:
    """Customers lost in the period, by reason, most frequent first."""
    start, end = period.bounds()
    where, args = _filter(who, None)
    return [(r[0], r[1]) for r in conn.execute(
        "SELECT COALESCE(NULLIF(c.lost_reason, ''), 'Sans raison'), COUNT(*) FROM customer c"
        f" WHERE c.company_id=? AND c.status='lost' AND c.stage_since>? AND c.stage_since<=?{where}"
        " GROUP BY 1 ORDER BY 2 DESC, 1", [company_id, start, end, *args])]


DELAY_STEPS = [("signed", "submitted"), ("submitted", "installed")]


def delays(conn: sqlite3.Connection, who: str | None = None, company_id: int = CO,
           now: datetime | None = None, days: int = 365) -> list[tuple[str, str, float | None, int]]:
    """Average days between two stages, for customers who reached the second one in the last
    `days` days: (from, to, average or None, number of customers)."""
    now = now or datetime.now()
    where, args = _filter(who, None)
    first: dict[tuple[int, str], datetime] = {}
    for cid, stage, moment in conn.execute(
            "SELECT a.customer_id, a.stage, MIN(a.created_at) FROM activity a JOIN customer c ON c.id=a.customer_id"
            f" WHERE a.company_id=? AND a.kind='stage' AND a.stage IS NOT NULL{where}"
            " GROUP BY a.customer_id, a.stage", [company_id, *args]):
        first[(cid, stage)] = datetime.strptime(moment, NOW_FORMAT)
    since = now - timedelta(days=days)
    out = []
    for a, b in DELAY_STEPS:
        gaps = [(end - first[(cid, a)]).total_seconds() / 86400 for (cid, stage), end in first.items()
                if stage == b and end >= since and (cid, a) in first and end >= first[(cid, a)]]
        out.append((a, b, sum(gaps) / len(gaps) if gaps else None, len(gaps)))
    return out
