
import os
import requests

from flask import Flask, render_template, request
from dotenv import load_dotenv
from datetime import datetime, timezone, timedelta
from collections import defaultdict

load_dotenv()

app = Flask(__name__)

API_KEY = os.getenv("OPENWEATHER_API_KEY")

BASE_URL = "https://api.openweathermap.org/data/2.5"


@app.template_filter("datetimeformat")
def datetimeformat(timestamp):
    return datetime.fromtimestamp(timestamp).strftime("%I:%M %p")


def get_weather(city):

    if not API_KEY:
        return None, None, "API key not configured. Check your .env file."

    try:
        # Current Weather API
        current_response = requests.get(
            f"{BASE_URL}/weather",
            params={
                "q": city,
                "appid": API_KEY,
                "units": "metric"
            },
            timeout=10
        )

        if current_response.status_code != 200:
            error = current_response.json().get(
                "message", "Unable to fetch weather."
            )
            return None, None, error

        current_data = current_response.json()

        # Forecast API
        forecast_response = requests.get(
            f"{BASE_URL}/forecast",
            params={
                "q": city,
                "appid": API_KEY,
                "units": "metric"
            },
            timeout=10
        )

        if forecast_response.status_code != 200:
            error = forecast_response.json().get(
                "message", "Unable to fetch forecast."
            )
            return None, None, error

        forecast_data = forecast_response.json()

        # Current Weather Details
        weather = {
            "city": current_data["name"],
            "country": current_data["sys"]["country"],
            "temperature": round(current_data["main"]["temp"]),
            "feels_like": round(current_data["main"]["feels_like"]),
            "humidity": current_data["main"]["humidity"],
            "wind_speed": round(
                current_data["wind"]["speed"] * 3.6, 1
            ),
            "pressure": current_data["main"]["pressure"],
            "description": current_data["weather"][0]["description"].title(),
            "icon": current_data["weather"][0]["icon"],
            "sunrise": current_data["sys"]["sunrise"],
            "sunset": current_data["sys"]["sunset"]
        }

        # City Timezone
        city_timezone = timezone(
            timedelta(seconds=forecast_data["city"]["timezone"])
        )

        # Hourly Forecast
        hourly = []

        for item in forecast_data["list"][:8]:

            forecast_time = datetime.fromtimestamp(
                item["dt"], tz=city_timezone
            )

            hourly.append({
                "time": forecast_time.strftime("%I %p").lstrip("0"),
                "temperature": round(item["main"]["temp"]),
                "icon": item["weather"][0]["icon"],
                "description": item["weather"][0]["description"].title()
            })

        # Group Forecast By Day
        daily_groups = defaultdict(list)

        for item in forecast_data["list"]:

            forecast_date = datetime.fromtimestamp(
                item["dt"], tz=city_timezone
            ).date()

            daily_groups[forecast_date].append(item)

        daily = []

        for forecast_date, items in list(daily_groups.items())[:5]:

            high = max(
                item["main"]["temp_max"] for item in items
            )

            low = min(
                item["main"]["temp_min"] for item in items
            )

            selected = min(
                items,
                key=lambda item: abs(
                    datetime.fromtimestamp(
                        item["dt"], tz=city_timezone
                    ).hour - 12
                )
            )

            day_name = forecast_date.strftime("%a")

            if forecast_date == datetime.now(city_timezone).date():
                day_name = "Today"

            daily.append({
                "day": day_name,
                "date": forecast_date.strftime("%d %b"),
                "high": round(high),
                "low": round(low),
                "icon": selected["weather"][0]["icon"],
                "description": selected["weather"][0]["description"].title()
            })

        forecast = {
            "hourly": hourly,
            "daily": daily
        }

        return weather, forecast, None

    except requests.exceptions.RequestException:
        return None, None, "Unable to connect to weather service."


# Home Route
from flask import Flask, render_template, request, redirect, url_for

@app.route("/", methods=["GET", "POST"])
def home():

    if request.method == "POST":
        city = request.form.get("city", "").strip()

        return redirect(url_for("home", city=city))

    city = request.args.get("city", "").strip()

    weather = None
    forecast = None
    error = None

    if city:
        weather, forecast, error = get_weather(city)

        if error and "not found" in error.lower():
            weather, forecast, error = get_weather(f"{city},IN")


    return render_template(
        "index.html",
        weather=weather,
        forecast=forecast,
        error=error,
        searched_city=city
    )


if __name__ == "__main__":
    app.run(debug=True)
