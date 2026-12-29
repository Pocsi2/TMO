import asyncio
import struct
import time
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock

from tmo.infrastructure.browser_layer_adapter import BrowserLayerAdapter

PNG_HEADER = b"\x89PNG\r\n\x1a\n" + bytes(8) + struct.pack(">II", 1, 1)


class BrowserLayerAdapterTests(IsolatedAsyncioTestCase):
    async def test_stalled_response_is_bounded(self):
        adapter = BrowserLayerAdapter(None, "capture", "target")
        adapter.DEADLINE_SECONDS = 0.02
        response = AsyncMock()
        response.header_value.return_value = "100"

        async def stalled_body():
            await asyncio.sleep(60)

        response.body.side_effect = stalled_body
        adapter.responses["image"] = response
        page = AsyncMock()
        page.evaluate.return_value = {"layers": [{"url": "image"}]}
        with self.assertRaises(TimeoutError):
            await adapter.finish(page, PNG_HEADER, None)
        self.assertIsNone(adapter.layout_sha256)

    async def test_aggregate_limit_rejects_before_reading_body(self):
        adapter = BrowserLayerAdapter(None, "capture", "target")
        adapter.MAX_TOTAL_BYTES = 5
        response = AsyncMock()
        response.header_value.return_value = "6"
        adapter.responses["image"] = response
        page = AsyncMock()
        page.evaluate.return_value = {"layers": [{"url": "image"}]}
        await adapter.finish(page, PNG_HEADER, None)
        response.body.assert_not_awaited()
        self.assertIsNone(adapter.layout_sha256)

    async def test_synchronous_processing_cannot_hold_event_loop(self):
        from unittest.mock import patch
        adapter = BrowserLayerAdapter(None, "capture", "target")
        adapter.DEADLINE_SECONDS = 0.02
        page = AsyncMock()
        page.evaluate.return_value = {"layers": []}

        def slow_publish(*args):
            time.sleep(0.2)
            return "late"

        with patch.object(adapter, "_publish", slow_publish):
            with self.assertRaises(TimeoutError):
                await adapter.finish(page, PNG_HEADER, None)
        self.assertIsNone(adapter.layout_sha256)
        await asyncio.sleep(0.25)
