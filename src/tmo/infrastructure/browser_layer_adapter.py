"""Extract a narrow, static image-only layout from the same browser session."""
import hashlib
import json
import asyncio
import struct
import threading
from concurrent.futures import ThreadPoolExecutor

from tmo.infrastructure.v5_snapshots import inspect_png, publish_once, safe_path, read_bounded

_asset_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tmo-layer")
_asset_slot = threading.Lock()


def publish_identical(path, data):
    """Allow content-addressed reuse only after verifying the existing bytes."""
    try:
        publish_once(path, data)
    except FileExistsError:
        if read_bounded(path) != data:
            raise ValueError("Content-addressed artifact conflict")


STATIC_LAYOUT = """() => {
 const body=document.body, root=document.documentElement;
 if (!body || devicePixelRatio!==1 || scrollX || scrollY ||
     document.querySelector('script,style,link[rel=stylesheet],iframe,svg,canvas,video,object') ||
     getComputedStyle(body).backgroundColor!=='rgb(255, 255, 255)' ||
     getComputedStyle(root).backgroundColor!=='rgba(0, 0, 0, 0)') return null;
 if (Array.from(body.childNodes).some(n => n.nodeType===3 && n.textContent.trim())) return null;
 const elements=Array.from(body.children);
 if (!elements.length || elements.length>64 || elements.some(e=>e.tagName!=='IMG')) return null;
 const layers=[];
 for (const e of elements) {
   const s=getComputedStyle(e), r=e.getBoundingClientRect();
   if (!e.complete || !e.naturalWidth || !e.currentSrc || s.position!=='absolute' ||
       s.transform!=='none' || s.opacity!=='1' || s.visibility!=='visible' ||
       s.display==='none' || s.zIndex!=='auto' || s.borderWidth!=='0px' ||
       s.padding!=='0px' || s.objectFit!=='fill' || r.width!==e.naturalWidth ||
       r.height!==e.naturalHeight || !Number.isInteger(r.x) || !Number.isInteger(r.y)) return null;
   layers.push({url:e.currentSrc,x:r.x,y:r.y});
 }
 return {viewport:[innerWidth,innerHeight],device_scale_factor:devicePixelRatio,layers};
}"""


class BrowserLayerAdapter:
    DEADLINE_SECONDS = 5
    MAX_TOTAL_BYTES = 16_000_000
    MAX_TOTAL_PIXELS = 16_000_000

    def __init__(self, root, cid, target, context=None):
        self.root, self.cid, self.target = root, cid, target
        self.context = context or {}
        self.responses = {}
        self.layout_sha256 = None

    def attach(self, page):
        def record(response):
            if response.request.resource_type == "image" and response.status == 200 and len(self.responses) < 64:
                self.responses[response.url] = response
        page.on("response", record)

    async def finish(self, page, screenshot, captured):
        # Optional extraction must not monopolize the shared browser worker.
        await asyncio.wait_for(self._finish(page, screenshot, captured), self.DEADLINE_SECONDS)

    async def _finish(self, page, screenshot, captured):
        """Unsupported pages remain blocked; never substitute screenshot crops."""
        layout = await page.evaluate(STATIC_LAYOUT)
        if not layout:
            return
        # The screenshot defines the requested region, including full-page and
        # extended captures. DOM coordinates are document coordinates at scroll 0.
        if len(screenshot) < 24 or screenshot[:8] != b"\x89PNG\r\n\x1a\n":
            return
        layout["size"] = list(struct.unpack_from(">II", screenshot, 16))
        browser = page.context.browser
        layout["browser_version"] = browser.version if browser else None
        assets = {}
        total_bytes = 0
        for item in layout["layers"]:
            if item["url"] in assets:
                continue
            response = self.responses.get(item["url"])
            if response is None:
                return
            length = await response.header_value("content-length")
            if not length or not length.isdigit() or int(length) > 8_000_000:
                return
            total_bytes += int(length)
            if total_bytes > self.MAX_TOTAL_BYTES:
                return
            data = await response.body()
            if len(data) != int(length):
                return
            assets[item["url"]] = data
        # A timed-out worker may finish a bounded write. Its output remains
        # unbound to the source event because the await never returns a digest.
        # Never queue more work behind it.
        if not _asset_slot.acquire(blocking=False):
            return
        def process():
            try:
                return self._publish(layout, assets, screenshot, captured)
            finally:
                _asset_slot.release()
        try:
            future = asyncio.get_running_loop().run_in_executor(_asset_worker, process)
        except BaseException:
            _asset_slot.release()
            raise
        self.layout_sha256 = await asyncio.shield(future)

    def _publish(self, layout, assets, screenshot, captured):
        from tmo.infrastructure.access_resilience import safe_endpoint
        layers, verified, pixels = [], {}, 0
        for url, data in assets.items():
            if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
                return None
            width, height = struct.unpack_from(">II", data, 16)
            pixels += width * height
            if not width or not height or pixels > self.MAX_TOTAL_PIXELS:
                return None
            digest = hashlib.sha256(data).hexdigest()
            if digest not in verified:
                verified[digest] = inspect_png(data)
            name = f"composition_assets/{self.cid}/{digest}.png"
            publish_identical(safe_path(self.root, name), data)
        for index, item in enumerate(layout["layers"]):
            digest = hashlib.sha256(assets[item["url"]]).hexdigest()
            name = f"composition_assets/{self.cid}/{digest}.png"
            layers.append({"resource_id": str(index) + ":" + digest, "path": name,
                "sha256": digest, "x": item["x"], "y": item["y"],
                "observed_at_utc": captured.isoformat(), "dimensions": list(verified[digest]),
                "resource_type": "PNG_IMAGE", "origin": safe_endpoint(item["url"]),
                "locator_sha256": hashlib.sha256(item["url"].encode()).hexdigest(),
                "provenance": "SAME_SESSION_BROWSER_RESPONSE"})
        doc = {"capture_id": self.cid, "target_utc": self.target,
               "source_sha256": hashlib.sha256(screenshot).hexdigest(),
               "size": layout["size"], "background": "white", "layers": layers,
               "manifest_schema": "temporal-composition/1", "context": self.context,
               "source_observed_at_utc": captured.isoformat(), "viewport": layout["viewport"],
               "device_scale_factor": layout["device_scale_factor"], "browser": "chromium",
               "browser_version": layout["browser_version"],
               "adapter": "static-png-response-layout/1"}
        encoded = json.dumps(doc, sort_keys=True).encode()
        digest = hashlib.sha256(encoded).hexdigest()
        publish_identical(safe_path(self.root, f"composition_inputs/{self.cid}/{digest}.json"), encoded)
        return digest
