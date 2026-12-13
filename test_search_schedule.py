import unittest
from datetime import datetime
from search_schedule import MADRID, should_collect


class ScheduleTests(unittest.TestCase):
    def test_backup_and_delayed_primary(self):
        for month, utc_hour in [(1, 8), (7, 7)]:
            now = datetime(2026, month, 14, 10, 17, tzinfo=MADRID)
            def due(time):
                return should_collect("schedule", now, {"search_started_at": time})
            self.assertTrue(due(f"2026-{month:02}-13T12:00:00Z"))
            self.assertTrue(due(f"2026-{month:02}-14T{utc_hour:02}:16:59Z"))
            self.assertFalse(due(f"2026-{month:02}-14T{utc_hour:02}:17:00Z"))
            self.assertFalse(due(now.isoformat()))
            self.assertTrue(should_collect("schedule", now.replace(hour=9), {}))
            self.assertFalse(should_collect("schedule", now.replace(hour=1), {}))
            self.assertFalse(should_collect("schedule", now, {"updated":now.isoformat()}))

    def test_manual_and_push(self):
        now = datetime.now(MADRID)
        current = {"search_started_at":now.isoformat()}
        self.assertTrue(should_collect("workflow_dispatch", now, current))
        self.assertFalse(should_collect("push", now, {}))
