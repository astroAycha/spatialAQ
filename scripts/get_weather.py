import openmeteo_requests
from datetime import date

import pandas as pd
import requests_cache
from retry_requests import retry

class WeatherDataDownloader:
	
    def __init__(self,
                 base_url: str = "https://archive-api.open-meteo.com/v1/archive"):
        self.base_url = base_url
        # Setup the Open-Meteo API client with cache and retry on error
        self.cache_session = requests_cache.CachedSession('.cache', expire_after = 3600)
        self.retry_session = retry(self.cache_session, retries = 5, backoff_factor = 0.2)
        self.openmeteo = openmeteo_requests.Client(session = self.retry_session)

    def get_weather_data(self, 
                         latitude: float, 
                         longitude: float, 
                         hourly_vars: list, 
                         start_date: str,
                         end_date: str):
        """
        Get historical weather data for a specific location.

        Parameters
        ----------
        latitude : float
            Latitude of the location.
        longitude : float
            Longitude of the location.
        hourly_vars : list
            List of hourly weather variables to retrieve.
        start_date : str
            Start date for weather retrieval in ISO format, e.g. "2026-04-01".
        end_date : str
            End date for weather retrieval in ISO format, e.g. "2026-06-30".

        Returns
        -------
        list
            A list of responses containing weather data for the specified parameters.
        """
        parsed_start = pd.to_datetime(start_date, format = "%Y-%m-%d", errors = "raise").date()
        parsed_end = pd.to_datetime(end_date, format = "%Y-%m-%d", errors = "raise").date()

        if parsed_start > parsed_end:
            raise ValueError("start_date must be earlier than or equal to end_date.")
        if parsed_end > date.today():
            raise ValueError("Historical weather requests require end_date to be today or earlier.")

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "hourly": hourly_vars,
            "start_date": start_date,
            "end_date": end_date,
        }
        
        responses = self.openmeteo.weather_api(self.base_url, params = params)
        
        return responses

    def parse_weather_responses(self, 
                                responses, 
                                hourly_vars: list) -> pd.DataFrame:
        """
        Parse the weather data responses into a single DataFrame.
        Parameters
        ----------
        responses : list
            A list of responses containing weather data.
        hourly_vars : list
            List of hourly weather variables to include in the DataFrame.
        
        Returns
        -------
        pd.DataFrame
            A DataFrame containing the parsed weather data.
        """
        dataframes = []
        for response in responses:
            hourly = response.Hourly()
            hourly_data = {
                "date": pd.date_range(
                    start=pd.to_datetime(hourly.Time(), unit="s", utc=True),
                    end=pd.to_datetime(hourly.TimeEnd(), unit="s", utc=True),
                    freq=pd.Timedelta(seconds=hourly.Interval()),
                    inclusive="left"
                )
            }
            for i, var_name in enumerate(hourly_vars):
                hourly_data[var_name] = hourly.Variables(i).ValuesAsNumpy()

            df = pd.DataFrame(hourly_data)
            df["latitude"] = response.Latitude()
            df["longitude"] = response.Longitude()
            df["source"] = "station"
            dataframes.append(df)

        return pd.concat(dataframes, ignore_index=True)
            


if __name__ == "__main__":

    responses = WeatherDataDownloader().get_weather_data(
        latitude = 52.52,
        longitude = 13.41,
        start_date = "2026-04-01",
        end_date = "2026-06-30",
        hourly_vars = ["temperature_2m", 
                    "relative_humidity_2m", 
                    "rain", "wind_speed_10m", 
                    "wind_direction_10m", 
                    "wind_speed_80m", 
                    "wind_direction_80m"])

    weather_df = WeatherDataDownloader().parse_weather_responses(responses,
                                                                hourly_vars=["temperature_2m",
                                                                            "relative_humidity_2m", 
                                                                            "rain", 
                                                                            "wind_speed_10m", 
                                                                            "wind_direction_10m", 
                                                                            "wind_speed_80m", 
                                                                            "wind_direction_80m"])


