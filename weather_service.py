from pathlib import Path
import json
import time
import urllib.error
import urllib.parse
import urllib.request


ROOT = Path(__file__).resolve().parent
WEATHER_PATH = ROOT / "config" / "weather.json"

LATITUDE = 43.2557
LONGITUDE = -79.8711
REFRESH_SECONDS = 10 * 60


WEATHER_CODES = {
    0: ("Sunny", "☀️"),
    1: ("Mainly clear", "🌤️"),
    2: ("Partly cloudy", "⛅"),
    3: ("Overcast", "☁️"),
    45: ("Fog", "🌫️"),
    48: ("Freezing fog", "🌫️"),
    51: ("Light drizzle", "🌦️"),
    53: ("Drizzle", "🌦️"),
    55: ("Heavy drizzle", "🌧️"),
    56: ("Freezing drizzle", "🌧️"),
    57: ("Freezing drizzle", "🌧️"),
    61: ("Light rain", "🌦️"),
    63: ("Rain", "🌧️"),
    65: ("Heavy rain", "🌧️"),
    66: ("Freezing rain", "🌧️"),
    67: ("Freezing rain", "🌧️"),
    71: ("Light snow", "🌨️"),
    73: ("Snow", "❄️"),
    75: ("Heavy snow", "❄️"),
    77: ("Snow grains", "🌨️"),
    80: ("Light showers", "🌦️"),
    81: ("Showers", "🌧️"),
    82: ("Heavy showers", "⛈️"),
    85: ("Snow showers", "🌨️"),
    86: ("Heavy snow showers", "❄️"),
    95: ("Thunderstorm", "⛈️"),
    96: ("Thunderstorm with hail", "⛈️"),
    99: ("Thunderstorm with hail", "⛈️"),
}


def weather_label(weather_code):
    return WEATHER_CODES.get(weather_code, ("Weather", "🌡️"))


def generate_weather_line(condition, temperature_c, weather_code):
    # Keep this small and rule-based for now.
    # Later, another service or local LLM can replace only this generated line
    # by writing the "line" field in config/weather.json.
    if temperature_c is None:
        return "Weather data is being annoying."

    if temperature_c >= 30:
        return "So sunny you can cook an egg out there."
    if temperature_c <= -5:
        return "A very serious jacket day."
    if weather_code in {61, 63, 65, 80, 81, 82}:
        return "Bring an umbrella, just in case."
    if weather_code in {71, 73, 75, 77, 85, 86}:
        return "Snow is doing snow things."
    if weather_code in {45, 48}:
        return "The city is wearing a low cloud."
    if weather_code in {95, 96, 99}:
        return "The sky has opinions."
    if weather_code in {0, 1, 2}:
        return "Pretty decent out there."

    return f"{condition}. That's the forecast."


def safe_error_weather(error):
    return {
        "temperature_c": None,
        "weather_code": None,
        "condition": "Weather unavailable",
        "icon": "🌡️",
        "line": "Weather data is being annoying.",
        "updated_at": time.time(),
        "error": str(error),
    }


def fetch_weather():
    params = urllib.parse.urlencode({
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "current": "temperature_2m,weather_code",
        "timezone": "America/Toronto",
    })
    url = f"https://api.open-meteo.com/v1/forecast?{params}"

    with urllib.request.urlopen(url, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))

    current = payload["current"]
    temperature_c = round(float(current["temperature_2m"]))
    weather_code = int(current["weather_code"])
    condition, icon = weather_label(weather_code)

    return {
        "temperature_c": temperature_c,
        "weather_code": weather_code,
        "condition": condition,
        "icon": icon,
        "line": generate_weather_line(condition, temperature_c, weather_code),
        "updated_at": time.time(),
        "error": None,
    }


def write_weather(weather):
    WEATHER_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = WEATHER_PATH.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(weather, indent=2))
    tmp_path.replace(WEATHER_PATH)


def refresh_once():
    try:
        write_weather(fetch_weather())
    except (KeyError, ValueError, urllib.error.URLError, TimeoutError) as err:
        write_weather(safe_error_weather(err))


def main():
    while True:
        refresh_once()
        time.sleep(REFRESH_SECONDS)


if __name__ == "__main__":
    main()
