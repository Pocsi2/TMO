"""Transactional per-origin admission for capture attempts."""
from datetime import timedelta
from uuid import uuid4

from tmo.domain.events import EventEnvelope, EventWrite


class HostAdmission:
    def __init__(self, store, clock, intervals=None, default_interval=1.0):
        self.store = store
        self.clock = clock
        self.intervals = dict(intervals or {})
        self.default_interval = default_interval
        if any(value < 0 for value in (*self.intervals.values(), default_interval)):
            raise ValueError("host intervals must be nonnegative")

    def reserve(self, request_id, attempt_id, endpoint, window_end):
        """Return (reservation ID, delay). A live reservation serializes each origin."""
        connection = self.store._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            now = self.clock.now_utc()
            rows = connection.execute(
                "SELECT event_type, payload_json, occurred_at_utc FROM events "
                "WHERE event_type IN ('AccessAttemptReserved','AccessAttemptReleased',"
                "'AccessRecoveryRequired','AccessRecoveryAuthorized') "
                "AND json_extract(payload_json, '$.endpoint') = ? ORDER BY append_sequence DESC", (endpoint,)
            ).fetchall()
            import json
            from datetime import datetime
            released = set()
            latest = None
            decision = None
            for row in rows:
                payload = json.loads(row["payload_json"])
                kind = row["event_type"]
                if kind == "AccessAttemptReleased":
                    released.add(payload["reservation_id"])
                elif kind == "AccessAttemptReserved":
                    stamp = datetime.fromisoformat(row["occurred_at_utc"])
                    latest = max(latest, stamp) if latest else stamp
                    if payload["reservation_id"] not in released:
                        expiry = datetime.fromisoformat(payload["expires_at_utc"])
                        if expiry > now:
                            connection.execute("ROLLBACK")
                            return None, min(1.0, (expiry - now).total_seconds())
                elif decision is None:
                    decision = kind
            if decision == "AccessRecoveryRequired":
                raise PermissionError("host access recovery requires documented authorization")
            interval = self.intervals.get(endpoint, self.default_interval)
            if latest and (now - latest).total_seconds() < interval:
                connection.execute("ROLLBACK")
                return None, interval - (now - latest).total_seconds()
            if now > window_end:
                raise TimeoutError("capture window closed before host admission")
            reservation = str(uuid4())
            event = EventEnvelope(uuid4(), "AccessAttemptReserved", request_id, 1, now,
                                  {"endpoint": endpoint, "attempt_id": attempt_id,
                                   "reservation_id": reservation, "expires_at_utc": window_end.isoformat()}, request_id)
            self.store._append_one(connection, EventWrite(event), self.store._format_utc(now))
            connection.execute("COMMIT")
            return reservation, 0
        except Exception:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            raise
        finally:
            connection.close()

    def release(self, request_id, attempt_id, endpoint, reservation):
        now = self.clock.now_utc()
        event = EventEnvelope(uuid4(), "AccessAttemptReleased", request_id, 1, now,
                              {"endpoint": endpoint, "attempt_id": attempt_id, "reservation_id": reservation}, request_id)
        self.store.append(event)
