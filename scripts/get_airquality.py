"""Download air quality data from the OpenAQ API for a given AOI and date range."""

import os
import logging
import time
import requests
from requests.exceptions import ConnectionError, HTTPError, RequestException
import pandas as pd
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


class AQDataDownloader:
    def __init__(self, base_url: str = "https://api.openaq.org/v3/"):
        self.base_url = base_url
        self.api_key = os.getenv("OPENAQ_API_KEY")
        self.headers = {"X-API-Key": self.api_key} if self.api_key else {}

    def find_sensors(self, bbox: tuple) -> pd.DataFrame:
        """
        Find sensors within a given bounding box.
        
        Parameters
        ----------
        bbox : tuple
            A tuple containing the bounding box coordinates 
            (min_lon, min_lat, max_lon, max_lat).

        Returns
        -------
        pd.DataFrame
        """
        url = "https://api.openaq.org/v3/locations"

        params = {
            "bbox": f"{bbox[0]},{bbox[1]},{bbox[2]},{bbox[3]}",
            "limit": 1000,
        }

        api_key = os.getenv("OPENAQ_API_KEY")
        headers = {"X-API-Key": api_key} if api_key else {}

        try:
            response = requests.get(url, params=params, headers=headers, timeout=30)
            response.raise_for_status()
        except HTTPError as e:
            status_code = e.response.status_code if e.response is not None else "unknown"
            if status_code == 401:
                print("OpenAQ API returned 401 Unauthorized. Set OPENAQ_API_KEY and retry.")
            else:
                print(f"OpenAQ API HTTP error: {e}")
            return pd.DataFrame()
        except (ConnectionError, RequestException) as e:
            print(f"Error fetching sensor locations: {e}")
            return pd.DataFrame()

        data = response.json()
        sensors_df = pd.json_normalize(data.get("results", []))
        print(f"Found {len(sensors_df)} sensors in the specified bounding box.")

        return sensors_df

#############

    def download_daily(self,
                        id: int,
                        pollutant: str,
                        start_date: str,
                        end_date: str) -> pd.DataFrame:
        """
        Download daily measurements for a single sensor.

        Parameters
        ----------
        id : int
            Sensor ID.
        pollutant : str
            Label used as the column name (e.g. 'PM2.5').
        start_date : str
            ISO date string, e.g. '2024-01-01'.
        end_date : str
            ISO date string, e.g. '2024-01-31'.

        Returns
        -------
        pd.DataFrame  with columns [Date, <pollutant>]
        """
        data_url = f"{self.base_url}sensors/{id}/measurements"
        all_results = []
        page = 1
        limit = 1000
        request_failed = False
        failure_detail = ""

        while True:
            params = {
                'datetime_from': start_date,
                'datetime_to': end_date,
                "page": page,
                "limit": limit
            }

            try:
                response = requests.get(url=data_url,
                                        params=params,
                                        headers=self.headers,
                                        timeout=30)
                response.raise_for_status()

            except ConnectionError as conn_err:
                request_failed = True
                failure_detail = f"connection error: {conn_err}"
                logging.error(f"Connection error for sensor {id}: {conn_err}")
                break

            except HTTPError as http_err:
                request_failed = True
                failure_detail = f"HTTP error: {http_err}"
                logging.error(f"HTTP error for sensor {id}: {http_err}")
                break

            else:
                data = response.json()
                results = data.get("results", [])

                if not results:
                    if page == 1:
                        logging.info(
                            f"Sensor {id}: no data in date range {start_date} to {end_date}"
                        )
                    else:
                        logging.info(f"No more results for sensor {id} (page {page})")
                    break

                all_results.extend(results)

                # v3 may return non-numeric "found" metadata (e.g. ">1").
                # Stop when a page returns fewer rows than requested.
                if len(results) < limit:
                    break

                page += 1

        if request_failed and not all_results:
            logging.warning(
                f"Sensor {id}: request/auth failure, no data returned ({failure_detail})"
            )
        else:
            logging.info(f"Sensor {id}: collected {len(all_results)} records")

        if not all_results:
            return pd.DataFrame(columns=['Date', pollutant])

        dates = [rec['period']['datetimeFrom']['local'] for rec in all_results]
        vals = [rec['value'] for rec in all_results]

        return pd.DataFrame({'Date': dates, pollutant: vals})

##########


    def fetch_pm25_sensors(self,
                        bbox: tuple,
                        start_date: str,
                        end_date: str) -> pd.DataFrame:

        sensors_df = self.find_sensors(bbox=bbox)

        if sensors_df.empty:
            logging.warning("No sensors found.")
            return pd.DataFrame()

        df_list = []
        for i in range(len(sensors_df)):
            for s in sensors_df['sensors'][i]:
                if s['parameter']['name'] == 'pm25':
                    sensor_id = s['id']
                    name = sensors_df.iloc[i]['name']
                    s_lat = sensors_df.iloc[i]['coordinates.latitude']
                    s_lon = sensors_df.iloc[i]['coordinates.longitude']

                    data = self.download_daily(id=sensor_id,
                                        pollutant='PM2.5',
                                        start_date=start_date,
                                        end_date=end_date)

                    if data.empty:
                        continue

                    data['name'] = name
                    data['id'] = str(sensor_id)+"_sensor"
                    data['latitude'] = s_lat
                    data['longitude'] = s_lon
                    df_list.append(data)

                    time.sleep(1)  # space out per-sensor requests

        if not df_list:
            return pd.DataFrame()

        result = pd.concat(df_list, ignore_index=True)
        result['Date'] = pd.to_datetime(result['Date']).dt.strftime('%Y-%m-%d %H:%M')
        logging.info(f"fetch_pm25_sensors: {result.shape[0]} total rows")
        return result
    

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    downloader = AQDataDownloader()
    bbox = (-80.10, 43.45, -78.75, 44.35)  # Example bounding box
    start_date = '2026-01-01'
    end_date = '2026-01-31'
    df = downloader.fetch_pm25_sensors(bbox=bbox, 
                                       start_date=start_date, 
                                       end_date=end_date)
    print(df.shape)