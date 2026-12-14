from __future__ import annotations

import sqlite3
from datetime import datetime

import pytest

from app.backup import (
    backup_database,
    daily_backup,
    latest_backup,
    prune_backups,
    sqlite_path_from_url,
)


def make_db(path) -> None:
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE t (x INTEGER)")
        connection.execute("INSERT INTO t VALUES (42)")


class TestBackup:
    def test_creates_consistent_copy(self, tmp_path) -> None:
        source = tmp_path / "src.sqlite3"
        make_db(source)
        target = backup_database(f"sqlite:///{source}", tmp_path / "backups")
        assert target.exists()
        with sqlite3.connect(target) as copy:
            assert copy.execute("SELECT x FROM t").fetchone() == (42,)

    def test_prune_keeps_newest_and_preserves_other_files(self, tmp_path) -> None:
        backup_dir = tmp_path / "backups"
        backup_dir.mkdir()
        for day in range(1, 6):
            (backup_dir / f"mfm_2026010{day}_000000.sqlite3").write_bytes(b"x")
        keep = backup_dir / "anotacoes.txt"
        keep.write_text("nao apagar")
        removed = prune_backups(backup_dir, keep=2)
        assert len(removed) == 3
        assert sorted(p.name for p in backup_dir.iterdir()) == [
            "anotacoes.txt",
            "mfm_20260104_000000.sqlite3",
            "mfm_20260105_000000.sqlite3",
        ]

    def test_latest_backup(self, tmp_path) -> None:
        backup_dir = tmp_path / "backups"
        backup_dir.mkdir()
        assert latest_backup(backup_dir) is None
        (backup_dir / "mfm_20260101_000000.sqlite3").write_bytes(b"a")
        newest = backup_dir / "mfm_20260102_000000.sqlite3"
        newest.write_bytes(b"b")
        assert latest_backup(backup_dir) == newest

    def test_daily_backup_runs_once_per_day(self, tmp_path) -> None:
        source = tmp_path / "src.sqlite3"
        make_db(source)
        url = f"sqlite:///{source}"
        backup_dir = tmp_path / "backups"
        moment = datetime(2026, 12, 14, 10, 0, 0)
        first = daily_backup(url, backup_dir, now=moment)
        assert first is not None
        second = daily_backup(url, backup_dir, now=moment)
        assert second is None
        next_day = daily_backup(url, backup_dir, now=datetime(2026, 12, 15, 9, 0, 0))
        assert next_day is not None
        assert len(list(backup_dir.glob("mfm_*.sqlite3"))) == 2

    def test_rejects_non_sqlite_url(self, tmp_path) -> None:
        with pytest.raises(ValueError):
            backup_database("postgresql://user:pass@host/db", tmp_path)

    def test_rejects_memory_database(self, tmp_path) -> None:
        with pytest.raises(ValueError):
            sqlite_path_from_url("sqlite:///:memory:")
