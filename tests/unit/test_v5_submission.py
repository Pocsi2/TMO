import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_observation import ObservationService
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class TestClock:
    def __init__(self):
        self.instant = datetime(2030, 1, 1, tzinfo=timezone.utc)
    def now_utc(self):
        return self.instant


class SubmissionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.clock = TestClock()
        self.store = SQLiteEventStore(self.root/"tmo.sqlite3")
        self.pipeline = CapturePipeline(self.store, self.root, self.clock)
        self.target = self.clock.instant + timedelta(days=1)
        self.url = "https://example.org/"

    def document(self, cid):
        folder = self.pipeline.materialize(cid)
        return json.loads((folder/"manifest.json").read_text(encoding="utf-8"))

    def test_temporal_view_preserves_authorization_and_registration_transitions(self):
        from tmo.application.capture_timeline import CaptureTimeline
        cid = self.pipeline.submit(self.url, self.target, authorize_observation=False, request_reconstruction=False)
        timeline = CaptureTimeline(self.store, self.pipeline.folder)
        self.assertEqual(timeline.view(cid)["observation"], "AWAITING_AUTHORIZATION")
        with patch.object(self.pipeline, "register_observation", return_value=None):
            self.pipeline.authorize_observation(cid, operator_confirmed=True)
        self.assertEqual(timeline.view(cid)["observation"], "SCHEDULING_PENDING")
        self.pipeline.register_observation(cid)
        self.assertEqual(timeline.view(cid)["observation"], "SCHEDULED")
        with patch.object(self.store, "list_events", wraps=self.store.list_events) as reads:
            timeline.view(cid)
            reads.assert_called_once_with(aggregate_id=cid)

    def test_temporal_view_reports_expired_and_failed_registration(self):
        from tmo.application.capture_timeline import CaptureTimeline
        timeline = CaptureTimeline(self.store, self.pipeline.folder)
        cid = self.pipeline.submit(self.url, self.target, authorize_observation=False, request_reconstruction=False)
        self.clock.instant = self.target + timedelta(minutes=1)
        self.pipeline.poll_schedule()
        self.assertEqual(timeline.view(cid)["observation"], "AUTHORIZATION_EXPIRED")
        self.clock.instant = self.target - timedelta(days=1)
        other = self.pipeline.submit(self.url, self.target, authorize_observation=False, request_reconstruction=False)
        with patch.object(self.pipeline, "register_observation", return_value=None):
            self.pipeline.authorize_observation(other, operator_confirmed=True)
        self.clock.instant = self.target + timedelta(minutes=1)
        with self.assertRaises(ValueError):
            self.pipeline.register_observation(other)
        self.assertEqual(timeline.view(other)["observation"], "SCHEDULING_FAILED")

    def test_temporal_view_ignores_legacy_schedule_without_consent(self):
        from uuid import uuid4
        from tmo.domain.events import EventEnvelope
        from tmo.application.capture_timeline import CaptureTimeline
        cid = self.pipeline.submit(self.url, self.target, authorize_observation=False, request_reconstruction=False)
        request = self.pipeline.events(cid)[0]
        self.store.append(EventEnvelope(uuid4(), "V5CaptureScheduled", cid, 1, self.clock.now_utc(),
            {"target_utc": self.target.isoformat()}, cid, request.event_id, "legacy:schedule"))
        self.assertIsNone(self.pipeline.registered_job(cid))
        view = CaptureTimeline(self.store, self.pipeline.folder).view(cid)
        self.assertEqual(view["observation"], "AWAITING_AUTHORIZATION")
        self.assertIn("V5CaptureScheduled", [event["type"] for event in view["events"]])

    def window(self):
        from PySide6.QtWidgets import QApplication
        from tmo.gui.v5_workspace import FilesystemWorkspace
        self.app = QApplication.instance() or QApplication([])
        window = FilesystemWorkspace(self.pipeline)
        self.addCleanup(window.close)
        window.url.setText(self.url)
        window.target.setText(self.target.isoformat())
        return window

    def test_T01_primary_gui_confirmation_registers_job(self):
        from PySide6.QtWidgets import QMessageBox, QPushButton
        window = self.window()
        button = next(b for b in window.findChildren(QPushButton) if b.text() == "PROGRAMAR CAPTURA")
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes) as confirmation:
            button.click()
        confirmation.assert_called_once()
        requests = [e for e in self.pipeline.events() if e.event_type == "V5CaptureRequested"]
        self.assertEqual(len(requests), 1)
        cid = requests[0].aggregate_id
        doc = self.document(cid)
        self.assertTrue(doc["request"]["observation_authorized"])
        self.assertTrue(doc["request"]["request_reconstruction"])
        self.assertEqual(doc["request"]["projection_strategy"], "CARRY_FORWARD_LAST_OBSERVATION")
        self.assertEqual(doc["observation"], "SCHEDULED")
        self.assertTrue(doc["observation_details"]["job_id"])
        self.assertIsNotNone(self.pipeline.registered_job(cid))
        self.assertIn("SCHEDULED", window.status.text())

    def test_T02_reconstruction_optional(self):
        cid = self.pipeline.submit(self.url, self.target, authorize_observation=True, request_reconstruction=False)
        doc = self.document(cid)
        self.assertEqual(doc["reconstruction"], "NOT_REQUESTED")
        self.assertEqual(doc["observation"], "SCHEDULED")
        self.assertEqual(doc["reconciliation"], "NOT_APPLICABLE")

    def test_T03_draft_has_no_job(self):
        window = self.window()
        window.save_draft()
        cid = next(e.aggregate_id for e in self.pipeline.events() if e.event_type == "V5CaptureRequested")
        self.assertEqual(self.document(cid)["observation"], "DRAFT")
        self.assertIsNone(self.pipeline.registered_job(cid))

    def test_T04_declined_confirmation_cannot_authorize(self):
        from PySide6.QtWidgets import QMessageBox
        window = self.window()
        with patch.object(QMessageBox, "question", return_value=QMessageBox.No):
            window.submit()
        self.assertFalse(self.pipeline.events())
        cid = self.pipeline.submit(self.url, self.target, request_reconstruction=False)
        with self.assertRaises(ValueError):
            self.pipeline.register_observation(cid)
        self.assertEqual(self.document(cid)["observation"], "AWAITING_AUTHORIZATION")

    def test_T05_restart_recovers_same_job(self):
        cid = self.pipeline.submit(self.url, self.target, authorize_observation=True, request_reconstruction=False)
        job = self.pipeline.registered_job(cid)
        restored = CapturePipeline(SQLiteEventStore(self.root/"tmo.sqlite3"), self.root, self.clock)
        restored.poll_schedule()
        self.assertEqual(restored.registered_job(cid), job)
        self.assertEqual(restored.events(cid)[0].payload["target_utc"], self.target.isoformat())

    def test_T06_duplicate_gui_submission(self):
        from PySide6.QtWidgets import QMessageBox
        window = self.window()
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            window.submit()
            window.submit()
        self.assertEqual(sum(e.event_type == "V5CaptureRequested" for e in self.pipeline.events()), 1)
        self.assertEqual(sum(e.event_type == "V5CaptureScheduled" for e in self.pipeline.events()), 1)

    def test_T09_gui_statuses_and_cancelled_dispatch(self):
        window = self.window()
        cid = self.pipeline.submit(self.url, self.target, authorize_observation=True, request_reconstruction=False)
        folder = self.pipeline.materialize(cid)
        self.pipeline.cancel_observation(cid, operator_confirmed=True)
        self.clock.instant = self.target
        self.pipeline.poll_schedule()
        from unittest.mock import Mock
        browser = Mock(side_effect=AssertionError("Cancelled capture launched"))
        ObservationService(self.pipeline, browser).dispatch(cid)
        browser.assert_not_called()
        window.select_file(window.model.index(str(folder)))
        self.assertIn("CANCELLED", window.status.text())
        self.assertIsNone(self.pipeline.registered_job(cid))

    def test_T09_gui_renders_each_lifecycle_state(self):
        from uuid import uuid4
        from tmo.domain.events import EventEnvelope
        window = self.window()
        cid = self.pipeline.submit(self.url, self.target, request_reconstruction=False)
        folder = self.pipeline.materialize(cid)
        index = window.model.index(str(folder))
        def check(status):
            self.pipeline.materialize(cid)
            window.select_file(index)
            self.assertIn(status, window.status.text())
        check("AWAITING_AUTHORIZATION")
        self.pipeline.authorize_observation(cid, operator_confirmed=True)
        check("SCHEDULED")
        cause = self.pipeline.registered_job(cid)
        for kind, status in (("V5CaptureDue", "DUE"), ("V5CaptureClaimed", "CAPTURING"),
                             ("V5ObservationFailed", "FAILED")):
            event = EventEnvelope(uuid4(), kind, cid, 1, self.clock.now_utc(), {}, cid,
                                  cause.event_id, "test:"+kind)
            self.store.append(event)
            cause = event
            check(status)

    def test_registration_failure_is_durable_and_retryable(self):
        original = self.store.append
        def fail_registration(event):
            if event.event_type == "V5CaptureScheduled":
                raise OSError("fixture failure")
            return original(event)
        with patch.object(self.store, "append", side_effect=fail_registration):
            cid = self.pipeline.submit(self.url, self.target, authorize_observation=True, request_reconstruction=False)
        self.assertEqual(self.document(cid)["observation"], "SCHEDULING_FAILED")
        self.assertIsNone(self.pipeline.registered_job(cid))
        self.pipeline.poll_schedule()
        self.assertIsNone(self.pipeline.registered_job(cid))
        self.pipeline.register_observation(cid)
        self.pipeline.materialize(cid)
        self.assertEqual(self.document(cid)["observation"], "SCHEDULED")
        self.assertEqual(sum(e.event_type == "V5CaptureScheduled" for e in self.pipeline.events(cid)), 1)

    def test_interrupted_registration_recovers_on_poll(self):
        with patch.object(self.pipeline, "register_observation", return_value=None):
            cid = self.pipeline.submit(self.url, self.target, authorize_observation=True, request_reconstruction=False)
        self.assertEqual(self.document(cid)["observation"], "SCHEDULING_PENDING")
        self.pipeline.poll_schedule()
        self.assertIsNotNone(self.pipeline.registered_job(cid))
        self.assertEqual(self.document(cid)["observation"], "SCHEDULED")

    def test_poll_respects_consent_order_and_cancelled_requests(self):
        from uuid import uuid4
        from tmo.domain.events import EventEnvelope
        draft = self.pipeline.submit(self.url, self.target, request_reconstruction=False)
        request = self.pipeline.events(draft)[0]
        self.store.append(EventEnvelope(uuid4(), "V5CaptureScheduled", draft, 1, self.clock.now_utc(),
            {"target_utc": self.target.isoformat()}, draft, request.event_id, "legacy:schedule"))
        with patch.object(self.pipeline, "register_observation", return_value=None):
            self.pipeline.authorize_observation(draft, operator_confirmed=True)
        self.assertIsNone(self.pipeline.registered_job(draft))
        cancelled = self.pipeline.submit(self.url, self.target, authorize_observation=True, request_reconstruction=False)
        self.pipeline.cancel_observation(cancelled, operator_confirmed=True)
        active = self.pipeline.submit(self.url, self.target, authorize_observation=True, request_reconstruction=False)
        self.clock.instant = self.target
        self.pipeline.poll_schedule()
        self.assertIsNotNone(self.pipeline.registered_job(draft))
        self.assertFalse(any(e.event_type == "V5CaptureDue" for e in self.pipeline.events(draft)))
        self.assertFalse(any(e.event_type == "V5CaptureDue" for e in self.pipeline.events(cancelled)))
        self.assertTrue(any(e.event_type == "V5CaptureDue" for e in self.pipeline.events(active)))
        self.pipeline.poll_schedule()
        self.assertEqual(sum(e.event_type == "V5CaptureDue" for e in self.pipeline.events(active)), 1)

    def test_concurrent_pollers_keep_one_due_decision(self):
        from threading import Barrier, Thread
        from unittest.mock import patch
        cid = self.pipeline.submit(self.url, self.target, authorize_observation=True,
                                   request_reconstruction=False)
        self.clock.instant = self.target
        second_clock = TestClock()
        second_clock.instant = self.target + timedelta(milliseconds=1)
        other = CapturePipeline(self.store, self.root, second_clock)
        barrier = Barrier(2)
        append = self.store.append
        errors = []
        def synchronized(event, *args, **kwargs):
            if event.event_type == "V5CaptureDue":
                barrier.wait(timeout=5)
            return append(event, *args, **kwargs)
        def poll(pipeline):
            try:
                pipeline.poll_schedule()
            except Exception as error:
                errors.append(error)
        with patch.object(self.store, "append", side_effect=synchronized):
            threads = [Thread(target=poll, args=(p,)) for p in (self.pipeline, other)]
            for thread in threads: thread.start()
            for thread in threads: thread.join(10)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(errors, [])
        self.assertEqual(sum(e.event_type == "V5CaptureDue" for e in self.pipeline.events(cid)), 1)

    def test_concurrent_registration_converges_on_same_job(self):
        from threading import Barrier, Thread
        from unittest.mock import patch
        cid = self.pipeline.submit(self.url, self.target, request_reconstruction=False)
        with patch.object(self.pipeline, "register_observation", return_value=None):
            self.pipeline.authorize_observation(cid, operator_confirmed=True)
        second_clock = TestClock()
        second_clock.instant = self.clock.instant + timedelta(milliseconds=1)
        other = CapturePipeline(self.store, self.root, second_clock)
        barrier = Barrier(2)
        append = self.store.append
        errors = []
        def synchronized(event, *args, **kwargs):
            if event.event_type == "V5CaptureScheduled":
                barrier.wait(timeout=5)
            return append(event, *args, **kwargs)
        def register(pipeline):
            try:
                pipeline.register_observation(cid)
            except Exception as error:
                errors.append(error)
        with patch.object(self.store, "append", side_effect=synchronized):
            threads = [Thread(target=register, args=(p,)) for p in (self.pipeline, other)]
            for thread in threads: thread.start()
            for thread in threads: thread.join(10)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(errors, [])
        self.assertEqual(sum(e.event_type == "V5CaptureScheduled" for e in self.pipeline.events(cid)), 1)
        self.assertIsNotNone(self.pipeline.registered_job(cid))
