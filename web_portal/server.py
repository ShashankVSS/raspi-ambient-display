from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from PIL import Image, ImageFilter
import shutil
import json
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]

ORIGINAL_DIR = ROOT / "uploads" / "original"
CLEAR_DIR = ROOT / "processed" / "clear"
BLUR_DIR = ROOT / "processed" / "blurred"

CONFIG_PATH = ROOT / "config" / "images.json"
SETTINGS_PATH = ROOT / "config" / "settings.json"
MOTION_PATH = ROOT / "config" / "motion.json"
OVERRIDE_PATH = ROOT / "config" / "override.json"
WEATHER_PATH = ROOT / "config" / "weather.json"

TARGET_SIZE = (3840, 2160)

DEFAULT_SETTINGS = {
    "photo_cycle_sec": 90,
    "blur_switch_ms": 4000,
    "widget_fade_ms": 6200,
    "brightness_threshold": 120,
    "active_timeout_sec": 30,
    "sleep_timeout_sec": 120,
    "motion_poll_ms": 1000,
    "motion_threshold": 25,
    "min_contour_area": 500,
    "motion_write_hz": 5
}

DEFAULT_MOTION = {
    "motion": False,
    "last_seen": None,
    "updated_at": None,
    "motion_score": 0
}

DEFAULT_OVERRIDE = {
    "enabled": False,
    "mode": None,
    "updated_at": None
}

DEFAULT_WEATHER = {
    "temperature_c": None,
    "weather_code": None,
    "condition": "Weather unavailable",
    "icon": "🌡️",
    "line": "Weather data is being annoying.",
    "updated_at": None,
    "error": None
}

VALID_OVERRIDE_MODES = {"active", "wallpaper", "sleep"}

app = FastAPI()

app.mount("/config", StaticFiles(directory=ROOT / "config"), name="config")
app.mount("/clear", StaticFiles(directory=CLEAR_DIR), name="clear")
app.mount("/blurred", StaticFiles(directory=BLUR_DIR), name="blurred")


@app.get("/")
def portal():
    return FileResponse(ROOT / "web_portal" / "static" / "index.html")


@app.get("/display")
def display():
    return FileResponse(
        ROOT / "web_portal" / "static" / "display" / "index.html"
    )


@app.get("/settings")
def get_settings():
    if not SETTINGS_PATH.exists():
        SETTINGS_PATH.write_text(json.dumps(DEFAULT_SETTINGS, indent=2))
        return DEFAULT_SETTINGS

    settings = DEFAULT_SETTINGS.copy()
    settings.update(json.loads(SETTINGS_PATH.read_text()))
    return settings


@app.post("/settings")
async def update_settings(settings: dict):
    merged = DEFAULT_SETTINGS.copy()
    merged.update(settings)

    SETTINGS_PATH.write_text(json.dumps(merged, indent=2))

    return {
        "ok": True,
        "settings": merged
    }


@app.get("/motion")
def get_motion():
    if not MOTION_PATH.exists():
        return DEFAULT_MOTION

    try:
        motion = DEFAULT_MOTION.copy()
        motion.update(json.loads(MOTION_PATH.read_text()))
        return motion
    except json.JSONDecodeError:
        return DEFAULT_MOTION


@app.get("/weather")
def get_weather():
    if not WEATHER_PATH.exists():
        return DEFAULT_WEATHER

    try:
        weather = DEFAULT_WEATHER.copy()
        weather.update(json.loads(WEATHER_PATH.read_text()))
        return weather
    except json.JSONDecodeError:
        return DEFAULT_WEATHER


@app.get("/override")
def get_override():
    if not OVERRIDE_PATH.exists():
        return DEFAULT_OVERRIDE

    try:
        override = DEFAULT_OVERRIDE.copy()
        override.update(json.loads(OVERRIDE_PATH.read_text()))
        return override
    except json.JSONDecodeError:
        return DEFAULT_OVERRIDE


@app.post("/override")
async def update_override(override: dict):
    enabled = bool(override.get("enabled", False))
    mode = override.get("mode")

    if not enabled:
        mode = None
    elif mode not in VALID_OVERRIDE_MODES:
        raise HTTPException(status_code=400, detail="Invalid override mode")

    saved = {
        "enabled": enabled,
        "mode": mode,
        "updated_at": time.time()
    }

    OVERRIDE_PATH.write_text(json.dumps(saved, indent=2))

    return {
        "ok": True,
        "override": saved
    }


def center_crop_resize(img: Image.Image, target_size=TARGET_SIZE) -> Image.Image:
    img = img.convert("RGB")

    src_w, src_h = img.size
    target_w, target_h = target_size

    src_ratio = src_w / src_h
    target_ratio = target_w / target_h

    if src_ratio > target_ratio:
        new_w = int(src_h * target_ratio)
        left = (src_w - new_w) // 2
        img = img.crop((left, 0, left + new_w, src_h))
    else:
        new_h = int(src_w / target_ratio)
        top = (src_h - new_h) // 2
        img = img.crop((0, top, src_w, top + new_h))

    return img.resize(target_size, Image.Resampling.LANCZOS)


def load_images():
    if not CONFIG_PATH.exists():
        return []

    return json.loads(CONFIG_PATH.read_text())


def save_images(images):
    CONFIG_PATH.write_text(json.dumps(images, indent=2))


@app.post("/upload")
async def upload_image(file: UploadFile = File(...)):
    image_id = str(uuid.uuid4())
    ext = Path(file.filename).suffix.lower() or ".jpg"

    original_path = ORIGINAL_DIR / f"{image_id}{ext}"
    clear_path = CLEAR_DIR / f"{image_id}.jpg"
    blurred_path = BLUR_DIR / f"{image_id}.jpg"

    with original_path.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    img = Image.open(original_path)
    clear = center_crop_resize(img)

    clear.save(clear_path, quality=95)

    blurred = clear.filter(ImageFilter.GaussianBlur(radius=32))
    blurred.save(blurred_path, quality=92)

    images = load_images()
    images.append({
        "id": image_id,
        "filename": file.filename,
        "clear": f"/clear/{image_id}.jpg",
        "blurred": f"/blurred/{image_id}.jpg",
    })
    save_images(images)

    return {
        "ok": True,
        "id": image_id
    }


@app.get("/images")
def list_images():
    return load_images()


@app.delete("/images/{image_id}")
def delete_image(image_id: str):
    images = load_images()
    images = [img for img in images if img["id"] != image_id]
    save_images(images)

    for folder in [ORIGINAL_DIR, CLEAR_DIR, BLUR_DIR]:
        for path in folder.glob(f"{image_id}.*"):
            path.unlink(missing_ok=True)

    return {"ok": True}
