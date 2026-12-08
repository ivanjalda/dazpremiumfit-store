import os, sys
from datetime import datetime, timezone
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import doctor


def test_motor_diario_atrasado_se_lanza():
    doctor.NOW = datetime(2026, 12, 8, 16, 0, tzinfo=timezone.utc)
    assert doctor._late_daily(23, 5) is True      # no trabajó hoy y ya pasaron 3 h de su hora
    assert doctor._late_daily(2, 5) is False      # ya trabajó hoy


def test_dentro_del_margen_no_se_lanza():
    doctor.NOW = datetime(2026, 12, 8, 7, 0, tzinfo=timezone.utc)
    assert doctor._late_daily(30, 5) is False
