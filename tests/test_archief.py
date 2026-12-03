import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import archief  # noqa: E402


def t(d, u):
    return datetime(2026, 12, d, u, tzinfo=timezone.utc)


def test_per_dag_slaat_vandaag_over():
    r = archief.per_dag([(t(1, 1), 10.0), (t(1, 2), 20.0), (t(2, 1), 5.0)], date(2026, 12, 2))
    assert r == {date(2026, 12, 1): (10.0, 15.0, 20.0, 2)}


def test_voeg_toe_overschrijft_nooit(tmp_path):
    f = tmp_path / "x.csv"
    rij = ["2026-12-01", "Lobith", "W", "cm", "1.0", "2.0", "3.0", "96"]
    assert archief.voeg_toe(f, [rij]) == 1
    wijzig = rij[:4] + ["9.0", "9.0", "9.0", "1"]
    nieuw = ["2026-12-02", "Lobith", "W", "cm", "1.0", "2.0", "3.0", "96"]
    assert archief.voeg_toe(f, [wijzig, nieuw]) == 1
    tekst = f.read_text()
    assert "9.0" not in tekst and "2026-12-02" in tekst
