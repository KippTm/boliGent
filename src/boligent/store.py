from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from boligent.models import Listing


@dataclass(slots=True)
class ListingDiff:
    listing: Listing
    kind: str  # "new" or "price_drop"
    previous_price_dkk: int | None = None


class ListingStore:
    """Lightweight SQLite store for deduplication and price-drop tracking."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS listings (
                unique_key TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                external_id TEXT NOT NULL,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                rent_dkk INTEGER NOT NULL,
                aconto_dkk INTEGER,
                total_monthly_dkk INTEGER NOT NULL,
                sqm REAL,
                rooms REAL,
                postal_code INTEGER,
                first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "ListingStore":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def is_initialized(self) -> bool:
        row = self._conn.execute(
            "SELECT value FROM meta WHERE key = 'initialized'"
        ).fetchone()
        return row is not None and row["value"] == "1"

    def mark_initialized(self) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self._conn.execute(
            "INSERT OR REPLACE INTO meta (key, value) VALUES ('initialized', '1')"
        )
        self._conn.execute(
            "INSERT OR REPLACE INTO meta (key, value) VALUES ('last_run_at', ?)",
            (now,),
        )
        self._conn.commit()

    def upsert_and_diff(
        self,
        listings: list[Listing],
        *,
        detect_price_drops: bool = True,
    ) -> list[ListingDiff]:
        """Record matching listings and return those that are new or dropped in price."""
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        diffs: list[ListingDiff] = []

        for item in listings:
            row = self._conn.execute(
                "SELECT total_monthly_dkk FROM listings WHERE unique_key = ?",
                (item.unique_key,),
            ).fetchone()

            total = item.total_monthly_dkk
            if row is None:
                self._conn.execute(
                    """
                    INSERT INTO listings (
                        unique_key, source, external_id, title, url,
                        rent_dkk, aconto_dkk, total_monthly_dkk, sqm, rooms,
                        postal_code, first_seen_at, last_seen_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item.unique_key,
                        item.source,
                        item.external_id,
                        item.title,
                        item.url,
                        item.rent_dkk,
                        item.aconto_dkk,
                        total,
                        item.sqm,
                        item.rooms,
                        item.postal_code,
                        now,
                        now,
                    ),
                )
                diffs.append(ListingDiff(listing=item, kind="new"))
            else:
                prev_total = int(row["total_monthly_dkk"])
                self._conn.execute(
                    """
                    UPDATE listings
                    SET title = ?, url = ?, rent_dkk = ?, aconto_dkk = ?,
                        total_monthly_dkk = ?, sqm = ?, rooms = ?,
                        postal_code = ?, last_seen_at = ?
                    WHERE unique_key = ?
                    """,
                    (
                        item.title,
                        item.url,
                        item.rent_dkk,
                        item.aconto_dkk,
                        total,
                        item.sqm,
                        item.rooms,
                        item.postal_code,
                        now,
                        item.unique_key,
                    ),
                )
                if detect_price_drops and total < prev_total:
                    diffs.append(
                        ListingDiff(
                            listing=item,
                            kind="price_drop",
                            previous_price_dkk=prev_total,
                        )
                    )

        self._conn.commit()
        return diffs

    def stats(self) -> dict[str, object]:
        total = self._conn.execute("SELECT COUNT(*) FROM listings").fetchone()[0]
        by_source = {
            row["source"]: row["cnt"]
            for row in self._conn.execute(
                "SELECT source, COUNT(*) AS cnt FROM listings GROUP BY source ORDER BY source"
            ).fetchall()
        }
        last_run = self._conn.execute(
            "SELECT value FROM meta WHERE key = 'last_run_at'"
        ).fetchone()
        return {
            "total_seen": total,
            "by_source": by_source,
            "last_run_at": last_run["value"] if last_run else None,
        }
