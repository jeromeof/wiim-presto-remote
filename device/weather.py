"""Weather and UTC offset from Open-Meteo (no API key needed)."""
import json
import http

_CODES = {0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog", 48: "Fog",
          51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle", 56: "Freezing drizzle",
          57: "Freezing drizzle", 61: "Light rain", 63: "Rain", 65: "Heavy rain",
          66: "Freezing rain", 67: "Freezing rain", 71: "Light snow", 73: "Snow",
          75: "Heavy snow", 77: "Snow grains", 80: "Showers", 81: "Showers",
          82: "Heavy showers", 85: "Snow showers", 86: "Snow showers",
          95: "Thunderstorm", 96: "Thunderstorm", 99: "Thunderstorm"}


def describe(code):
    return _CODES.get(code, "")


def parse(data):
    now, day = data["current"], data["daily"]
    rain = day.get("precipitation_probability_max", [None])[0]
    return {"temp": round(now["temperature_2m"]), "text": describe(now.get("weather_code")),
            "high": round(day["temperature_2m_max"][0]), "low": round(day["temperature_2m_min"][0]),
            "rain": rain, "offset": int(data.get("utc_offset_seconds", 0))}


async def locate(city):
    """'Dublin' or 'Dublin, IE' -> {'name', 'lat', 'lon'} or None."""
    name, _, country = city.partition(",")
    url = "http://geocoding-api.open-meteo.com/v1/search?count=10&name=" + http.quote(name.strip())
    results = json.loads(await http.fetch(url)).get("results") or []
    country = country.strip().upper()
    for item in results:
        if not country or item.get("country_code", "").upper() == country:
            return {"name": item["name"], "lat": item["latitude"], "lon": item["longitude"]}
    return None


async def current(place, units="metric"):
    url = ("http://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
           "&current=temperature_2m,weather_code"
           "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max"
           "&timezone=auto&forecast_days=1") % (place["lat"], place["lon"])
    if units == "imperial":
        url += "&temperature_unit=fahrenheit"
    return parse(json.loads(await http.fetch(url)))
