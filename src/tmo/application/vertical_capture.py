"""Bounded vertical screenshot preparation without changing the browser viewport."""
import asyncio

MODES = ("VIEWPORT", "FULL_PAGE", "EXTENDED_VIEWPORT")
MAX_HEIGHT = 8192
MAX_PIXELS = 16_000_000


def validate_mode(mode, height):
    if mode not in MODES:
        raise ValueError("Unknown capture mode")
    if type(height) is not int or not 1 <= height <= MAX_HEIGHT:
        raise ValueError("Extended height must be between 1 and 8192 pixels")


async def document_size(page):
    return await page.evaluate("""() => ({
      width: Math.max(document.documentElement.scrollWidth, document.body?.scrollWidth || 0, innerWidth),
      height: Math.max(document.documentElement.scrollHeight, document.body?.scrollHeight || 0, innerHeight),
      viewportWidth: innerWidth, viewportHeight: innerHeight, scale: devicePixelRatio
    })""")


async def prepare_vertical(page, mode, extended_height, viewport, timeout_ms):
    validate_mode(mode, extended_height)
    size = await document_size(page)
    if size["scale"] != 1 or (size["viewportWidth"], size["viewportHeight"]) != viewport:
        raise ValueError("Browser viewport or device scale changed")
    if mode == "VIEWPORT":
        return {**size, "captureWidth": viewport[0], "captureHeight": viewport[1], "steps": 0}
    height = size["height"] if mode == "FULL_PAGE" else min(size["height"], extended_height)
    width = size["width"] if mode == "FULL_PAGE" else viewport[0]
    def check(w, h):
        if w > 8192 or h > MAX_HEIGHT or w*h > MAX_PIXELS:
            raise ValueError("Requested document exceeds the PNG integrity limits")
    check(width, height)
    async def warm():
        nonlocal size, height, width
        y, steps = 0, 0
        try:
            while y < height:
                x = 0
                while x < width:
                    if steps >= 32:
                        raise ValueError("Lazy loading exceeded the 32-scroll limit")
                    await page.evaluate("([x,y]) => window.scrollTo({left:x,top:y,behavior:'instant'})", [x,y])
                    # Give intersection observers a turn, then wait only for visible editorial images.
                    await page.wait_for_timeout(100)
                    try:
                        await page.wait_for_function("""() => Array.from(document.images).every(i => {
                          const r=i.getBoundingClientRect();
                          const relevant=i.closest('main,article,figure,[role=main]') &&
                            !i.closest('[data-ad],.advertisement,.ad-slot,header,nav,footer');
                          return !relevant || r.bottom<=0 || r.top>=innerHeight || r.right<=0 ||
                            r.left>=innerWidth || i.complete;
                        })""", timeout=min(1500, timeout_ms))
                    except Exception as error:
                        if type(error).__name__ != "TimeoutError":
                            raise
                        raise ValueError("Visible editorial images did not finish loading within the capture budget") from error
                    steps += 1
                    size = await document_size(page)
                    height = size["height"] if mode == "FULL_PAGE" else min(size["height"], extended_height)
                    width = size["width"] if mode == "FULL_PAGE" else viewport[0]
                    check(width, height)
                    x += max(1, int(viewport[0]*0.8))
                y += max(1, int(viewport[1]*0.8))
            return steps
        finally:
            await page.evaluate("() => window.scrollTo({left:0,top:0,behavior:'instant'})")
    steps = await asyncio.wait_for(warm(), timeout=min(12, timeout_ms/1000))
    return {**size, "captureWidth": width, "captureHeight": height, "steps": steps}


async def take_vertical(page, mode, metadata, timeout_ms):
    if mode == "VIEWPORT":
        return await page.screenshot(type="png", full_page=False, timeout=timeout_ms)
    if mode == "FULL_PAGE":
        return await page.screenshot(type="png", full_page=True, timeout=timeout_ms)
    return await page.screenshot(type="png", full_page=True, timeout=timeout_ms,
        clip={"x": 0, "y": 0, "width": metadata["captureWidth"], "height": metadata["captureHeight"]})
