# GTA Air Quality Monitor

Spatiotemporal PM2.5 modeling and monitoring pipeline for the Greater Toronto Area.

## Overview

This project fuses ground-based PM2.5 sensor readings with satellite and geospatial
covariates to model air quality across the GTA at locations without direct monitoring.

- **Sensors:** 25 stations, hourly PM2.5 readings (OpenAQ), 2-3 month study window
- **AOI:** Greater Toronto Area (`-80.10, 43.45, -78.75, 44.35`)
- **Modeling approach:** Random Forest on covariates, with residual kriging to
  recover spatial structure and quantify prediction uncertainty
- **Validation:** Leave-N-stations-out cross-validation (station-grouped, not random
  row splits) to avoid spatial leakage from repeated hourly readings at the same sites

## Covariates

| Type | Features | Source |
|---|---|---|
| Static | Distance to highway/arterial, distance to lake, land cover | Overture Maps (DuckDB spatial), ESA WorldCover |
| Daily | NO₂, CO, Aerosol Index, AOD | Sentinel-5P (TROPOMI), MODIS MAIAC |
| Temporal | Hour of day, day of week, weather | Open-Meteo |

## Status

Early development

