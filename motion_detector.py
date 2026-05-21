from pathlib import Path
import json
import os
import time

try:
    import cv2
except ModuleNotFoundError:
    cv2 = None


CAMERA_INDEX = 0
FRAME_WIDTH = 320
FRAME_HEIGHT = 180
MOTION_THRESHOLD = 25
MIN_CONTOUR_AREA = 500
WRITE_HZ = 5

ROOT = Path(__file__).resolve().parent
MOTION_PATH = ROOT / "config" / "motion.json"

SETTINGS_PATH = ROOT / "config" / "settings.json"

DEFAULT_MOTION_SETTINGS = {
    "motion_threshold": MOTION_THRESHOLD,
    "min_contour_area": MIN_CONTOUR_AREA,
    "motion_write_hz": WRITE_HZ,
}

def load_motion_settings():
    settings = DEFAULT_MOTION_SETTINGS.copy()

    try:
        if SETTINGS_PATH.exists():
            loaded = json.loads(SETTINGS_PATH.read_text())
            settings.update({
                key: loaded[key]
                for key in DEFAULT_MOTION_SETTINGS
                if key in loaded
            })
    except Exception:
        pass

    settings["motion_threshold"] = int(settings["motion_threshold"])
    settings["min_contour_area"] = float(settings["min_contour_area"])
    settings["motion_write_hz"] = max(1, float(settings["motion_write_hz"]))

    return settings

def write_motion_state(state):
    MOTION_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp_path = MOTION_PATH.with_suffix(".json.tmp")
    temp_path.write_text(json.dumps(state, indent=2))
    os.replace(temp_path, MOTION_PATH)


def error_state(message):
    return {
        "motion": False,
        "last_seen": None,
        "updated_at": time.time(),
        "motion_score": 0,
        "error": message,
    }


def preprocess(frame):
    frame = cv2.resize(frame, (FRAME_WIDTH, FRAME_HEIGHT))
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return cv2.GaussianBlur(gray, (21, 21), 0)


def open_camera():
    camera = cv2.VideoCapture(CAMERA_INDEX)
    if not camera.isOpened():
        camera.release()
        return None

    camera.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)
    return camera


def detect_motion():
    settings = load_motion_settings()
    delay = 1 / settings["motion_write_hz"]
    last_settings_read = 0
    last_seen = None
    background = None

    while True:
        camera = open_camera()
        if camera is None:
            write_motion_state(error_state(f"Could not open camera index {CAMERA_INDEX}"))
            time.sleep(delay)
            continue

        background = None

        try:
            while True:
                ok, frame = camera.read()
                now = time.time()
                if now - last_settings_read > 2:
                    settings = load_motion_settings()
                    delay = 1 / settings["motion_write_hz"]
                    last_settings_read = now

                if not ok or frame is None:
                    write_motion_state(error_state("Could not read frame from camera"))
                    break

                current = preprocess(frame)

                if background is None:
                    background = current
                    motion_score = 0
                    motion = False
                else:
                    delta = cv2.absdiff(background, current)
                    _, threshold = cv2.threshold(
                        delta,
                        settings["motion_threshold"],
                        255,
                        cv2.THRESH_BINARY
                    )
                    threshold = cv2.dilate(threshold, None, iterations=2)
                    contours, _ = cv2.findContours(
                        threshold,
                        cv2.RETR_EXTERNAL,
                        cv2.CHAIN_APPROX_SIMPLE,
                    )

                    motion_score = sum(cv2.contourArea(contour) for contour in contours)
                    motion = any(
                        cv2.contourArea(contour) >= settings["min_contour_area"]
                        for contour in contours
                    )

                    if motion:
                        last_seen = now

                    background = cv2.addWeighted(background, 0.95, current, 0.05, 0)

                write_motion_state({
                    "motion": motion,
                    "last_seen": last_seen,
                    "updated_at": now,
                    "motion_score": motion_score,
                })

                time.sleep(delay)
        finally:
            camera.release()


if __name__ == "__main__":
    if cv2 is None:
        write_motion_state(error_state("OpenCV is not installed. Run: pip install opencv-python"))
        raise SystemExit(1)

    detect_motion()
