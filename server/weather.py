from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("weather")

NWS_API_BASE_URL = "https://api.weather.gov"
USER_AGENT = "weather-mcp/1.0"


@mcp.resource("config://app")
def get_config() -> str:
    """Static configuration data"""
    return "App configuration here"


@mcp.resource("echo://{message}")
def echo_resource(message: str) -> str:
    """Echo a message as a resource"""
    return f"Resource echo: {message}"


async def make_nws_request(url: str) -> dict[str, Any] | None:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/geo+json",
    }

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, headers=headers, timeout=30.0)
            response.raise_for_status()
            return response.json()
        except Exception:
            return None


async def get_points_data(latitude: float, longitude: float) -> dict[str, Any] | None:
    url = f"{NWS_API_BASE_URL}/points/{latitude},{longitude}"
    data = await make_nws_request(url)
    if not data:
        return None
    return data.get("properties")


def format_alert(feature: dict) -> str:
    props = feature["properties"]
    return f"""
Event: {props.get("event", "Unknown")}
Severity: {props.get("severity", "Unknown")}
Area: {props.get("areaDesc", "Unknown")}
Start Time: {props.get("onset", props.get("startTime", "Unknown"))}
End Time: {props.get("ends", props.get("endTime", "Unknown"))}
Description: {props.get("description", "No description available")}
Instructions: {props.get("instruction", "No specific instructions provided")}
"""


@mcp.tool()
async def get_alerts(state: str) -> str:
    """Get weather alerts for a US state.

    Args:
        state: Two-letter US state code (e.g. CA, NY)
    """
    url = f"{NWS_API_BASE_URL}/alerts/active/area/{state.upper()}"
    data = await make_nws_request(url)

    if not data or "features" not in data:
        return "Unable to fetch alerts or no alerts found."

    if not data["features"]:
        return "No active alerts for this state."

    alerts = [format_alert(feature) for feature in data["features"][:5]]
    result = "\n---\n".join(alerts)
    if len(data["features"]) > 5:
        result += f"\n\n(Showing 5 of {len(data['features'])} active alerts.)"
    return result


@mcp.tool()
async def get_alerts_by_location(latitude: float, longitude: float) -> str:
    """Get active weather alerts for a specific latitude/longitude.

    Args:
        latitude: Latitude of the location
        longitude: Longitude of the location
    """
    url = f"{NWS_API_BASE_URL}/alerts/active?point={latitude},{longitude}"
    data = await make_nws_request(url)

    if not data or "features" not in data:
        return "Unable to fetch alerts for this location."

    if not data["features"]:
        return "No active alerts for this location."

    alerts = [format_alert(feature) for feature in data["features"]]
    return "\n---\n".join(alerts)


@mcp.tool()
async def get_forecast(latitude: float, longitude: float) -> str:
    """Get a multi-day weather forecast for a location.

    Args:
        latitude: Latitude of the location
        longitude: Longitude of the location
    """
    points = await get_points_data(latitude, longitude)
    if not points:
        return "Unable to fetch forecast data for this location."

    forecast_data = await make_nws_request(points["forecast"])
    if not forecast_data:
        return "Unable to fetch detailed forecast."

    periods = forecast_data["properties"]["periods"]
    forecasts = []
    for period in periods[:5]:
        forecasts.append(
            f"""
{period["name"]}:
Temperature: {period["temperature"]}°{period["temperatureUnit"]}
Wind: {period["windSpeed"]} {period["windDirection"]}
Forecast: {period["detailedForecast"]}
"""
        )

    return "\n---\n".join(forecasts)


@mcp.tool()
async def get_hourly_forecast(latitude: float, longitude: float) -> str:
    """Get an hourly weather forecast for the next 24 hours.

    Args:
        latitude: Latitude of the location
        longitude: Longitude of the location
    """
    points = await get_points_data(latitude, longitude)
    if not points:
        return "Unable to fetch hourly forecast for this location."

    hourly_url = points.get("forecastHourly")
    if not hourly_url:
        return "Hourly forecast is not available for this location."

    hourly_data = await make_nws_request(hourly_url)
    if not hourly_data:
        return "Unable to fetch hourly forecast details."

    periods = hourly_data["properties"]["periods"][:24]
    if not periods:
        return "No hourly forecast periods available."

    lines = []
    for period in periods:
        lines.append(
            f"{period['startTime']}: "
            f"{period['temperature']}°{period['temperatureUnit']}, "
            f"{period.get('shortForecast', 'No summary')}, "
            f"Wind {period.get('windSpeed', 'Unknown')} {period.get('windDirection', '')}, "
            f"Precip {period.get('probabilityOfPrecipitation', {}).get('value', 0)}%"
        )

    return "\n".join(lines)


@mcp.tool()
async def get_current_conditions(latitude: float, longitude: float) -> str:
    """Get current weather conditions from the nearest observation station.

    Args:
        latitude: Latitude of the location
        longitude: Longitude of the location
    """
    points = await get_points_data(latitude, longitude)
    if not points:
        return "Unable to find weather data for this location."

    stations_url = points.get("observationStations")
    if not stations_url:
        return "No observation stations found for this location."

    stations_data = await make_nws_request(stations_url)
    if not stations_data or not stations_data.get("features"):
        return "Unable to fetch nearby observation stations."

    station_id = stations_data["features"][0]["properties"]["stationIdentifier"]
    observation_url = f"{NWS_API_BASE_URL}/stations/{station_id}/observations/latest"
    observation = await make_nws_request(observation_url)

    if not observation:
        return "Unable to fetch current conditions."

    props = observation["properties"]
    temp_c = props.get("temperature", {}).get("value")
    temp_f = round(temp_c * 9 / 5 + 32, 1) if temp_c is not None else "Unknown"
    humidity = props.get("relativeHumidity", {}).get("value")
    wind_speed = props.get("windSpeed", {}).get("value")
    wind_direction = props.get("windDirection", {}).get("value")
    description = props.get("textDescription", "No description available")
    timestamp = props.get("timestamp", "Unknown")

    return f"""
Station: {station_id}
Observed At: {timestamp}
Conditions: {description}
Temperature: {temp_f}°F
Humidity: {round(humidity, 1) if humidity is not None else "Unknown"}%
Wind Speed: {round(wind_speed * 2.237, 1) if wind_speed is not None else "Unknown"} mph
Wind Direction: {round(wind_direction) if wind_direction is not None else "Unknown"}°
"""


@mcp.tool()
async def get_location_info(latitude: float, longitude: float) -> str:
    """Get location metadata such as city, state, timezone, and forecast office.

    Args:
        latitude: Latitude of the location
        longitude: Longitude of the location
    """
    points = await get_points_data(latitude, longitude)
    if not points:
        return "Unable to fetch location information."

    relative = points.get("relativeLocation", {}).get("properties", {})
    city = relative.get("city", "Unknown")
    state = relative.get("state", "Unknown")
    timezone = points.get("timeZone", "Unknown")
    forecast_office = points.get("cwa", "Unknown")
    grid_id = points.get("gridId", "Unknown")
    grid_x = points.get("gridX", "Unknown")
    grid_y = points.get("gridY", "Unknown")
    radar = points.get("radarStation", "Unknown")

    return f"""
Location: {city}, {state}
Timezone: {timezone}
Forecast Office: {forecast_office}
Grid: {grid_id} ({grid_x}, {grid_y})
Radar Station: {radar}
Coordinates: {latitude}, {longitude}
"""


def main():
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
