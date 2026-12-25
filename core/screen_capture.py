import base64
import io
from dataclasses import dataclass
import mss
from PIL import Image


@dataclass
class ScreenShotData:
    b64: str
    mime_type: str
    screen_width: int
    screen_height: int


def capture_screen(
    image_format: str = "WEBP",
    quality: int = 72,
    max_width: int = 1280,
    monitor_index: int = 1,
) -> ScreenShotData:
    with mss.mss() as sct:
        monitors = sct.monitors
        idx = monitor_index if 0 < monitor_index < len(monitors) else 1
        mon = monitors[idx]
        raw = sct.grab(mon)
        img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")

    screen_w, screen_h = img.size
    if screen_w > max_width:
        ratio = max_width / float(screen_w)
        img = img.resize((max_width, int(screen_h * ratio)), Image.Resampling.BILINEAR)

    fmt = image_format.upper() if image_format.upper() in ("WEBP", "JPEG") else "WEBP"
    buf = io.BytesIO()
    if fmt == "WEBP":
        img.save(buf, format="WEBP", quality=quality, method=2)
        mime = "image/webp"
    else:
        img.save(buf, format="JPEG", quality=quality, optimize=True)
        mime = "image/jpeg"

    return ScreenShotData(
        b64=base64.b64encode(buf.getvalue()).decode("ascii"),
        mime_type=mime,
        screen_width=screen_w,
        screen_height=screen_h,
    )
