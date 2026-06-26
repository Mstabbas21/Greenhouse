import time
from datetime import datetime

from influxdb_client import InfluxDBClient
from influxdb_client import Point
from influxdb_client.client.write_api import SYNCHRONOUS

from plc_connection import read_d_register


from dotenv import load_dotenv
import os

load_dotenv()

INFLUX_URL = os.getenv("INFLUX_URL")
INFLUX_ORG = os.getenv("INFLUX_ORG")
INFLUX_BUCKET = os.getenv("INFLUX_BUCKET")
INFLUX_TOKEN = os.getenv("INFLUX_TOKEN")

STATION = 1

def safe_div(value, divider):

    if value is None:
        return 0

    return value / divider

def start_sensor_logger():

    influx_client = InfluxDBClient(
        url=INFLUX_URL,
        token=INFLUX_TOKEN,
        org=INFLUX_ORG
    )

    write_api = influx_client.write_api(
        write_options=SYNCHRONOUS
    )

    print("✅ Sensor Logger Started")

    while True:

        try:

            current_time = datetime.now().strftime("%H:%M:%S")

            raw_d500 = read_d_register(500)
            raw_d510 = read_d_register(510)
            raw_d520 = read_d_register(520)
            raw_d530 = read_d_register(530)
            raw_d540 = read_d_register(540)

            raw_d550 = read_d_register(550)
            raw_d560 = read_d_register(560)
            raw_d570 = read_d_register(570)
            raw_d580 = read_d_register(580)
            raw_d590 = read_d_register(590)

            raw_d600 = read_d_register(600)
            raw_d610 = read_d_register(610)
            raw_d620 = read_d_register(620)

            raw_d630 = read_d_register(630)
            raw_d640 = read_d_register(640)
            raw_d650 = read_d_register(650)
            raw_d660 = read_d_register(660)

            raw_d670 = read_d_register(670)
            raw_d680 = read_d_register(680)
            raw_d690 = read_d_register(690)

            raw_d700 = read_d_register(700)
            raw_d710 = read_d_register(710)

            # Weather station
            raw_d720 = read_d_register(720)   #temperature
            raw_d730 = read_d_register(730)   #humidity
            raw_d740 = read_d_register(740)   #pressure
            raw_d750 = read_d_register(750)   #wind direction
            raw_d760 = read_d_register(760)   #wind speed
            raw_d770 = read_d_register(770)   #PM 2.5
            raw_d780 = read_d_register(780)   #PM 10
            raw_d790 = read_d_register(790)   #noise



            DO_main = safe_div(raw_d500, 100.0)
            water_temp = safe_div(raw_d510, 10.0)
            water_quality_temp = safe_div(raw_d550, 10.0)
            pH = safe_div(raw_d560, 100.0)
            EC = safe_div(raw_d570, 1.0)
            TDS = safe_div(raw_d580, 1.0)
            salinity = safe_div(raw_d590, 1.0)
            dissolved_oxygen = safe_div(raw_d600, 100.0)
            turbidity = safe_div(raw_d610, 10.0)
            orp=safe_div(raw_d620,10)

            temperature_air = safe_div(raw_d520, 100.0)
            humidity_air = safe_div(raw_d530, 100.0)
            oxygen = safe_div(raw_d540, 100.0)

           
            soil_temperature = safe_div(raw_d630, 10.0)
            soil_moisture = safe_div(raw_d640, 10.0)
            soil_pH = safe_div(raw_d650, 10.0)
            soil_conductivity = safe_div(raw_d660, 1.0)

            nitrogen = safe_div(raw_d670, 1.0)
            phosphorus = safe_div(raw_d680, 1.0)
            potassium = safe_div(raw_d690, 1.0)

            irradiation = safe_div(raw_d700, 100.0)
            uv_index = safe_div(raw_d710, 1.0)


            weather_temp=safe_div(raw_d720,1000)
            weather_hum=safe_div(raw_d730,1000)
            weather_pressure=safe_div(raw_d740,1000)
            weather_wind_dir=safe_div(raw_d750,1000)
            weather_wind_speed=safe_div(raw_d760,1000)
            weather_pm2=safe_div(raw_d770,1000)
            weather_pm10=safe_div(raw_d780,1000)
            weather_noise=safe_div(raw_d790,1000)



            point_env = Point("environment_metrics") \
                .tag("station", str(STATION)) \
                .field("temperature_air", float(temperature_air)) \
                .field("humidity_air", float(humidity_air)) \
                .field("oxygen_concentration", float(oxygen)) \
                .time(datetime.utcnow())

            point_water = Point("water_quality_metrics") \
                .tag("station", str(STATION)) \
                .field("water_temperature", float(water_temp)) \
                .field("water_quality_temperature", float(water_quality_temp)) \
                .field("pH", float(pH)) \
                .field("EC", float(EC)) \
                .field("TDS", float(TDS)) \
                .field("salinity", float(salinity)) \
                .field("dissolved_oxygen", float(dissolved_oxygen)) \
                .field("DO_main", float(DO_main)) \
                .field("turbidity", float(turbidity)) \
                .field("ORP", float(orp)) \
                .time(datetime.utcnow())

            point_soil = Point("soil_metrics") \
                .tag("station", str(STATION)) \
                .field("soil_temperature", float(soil_temperature)) \
                .field("soil_moisture", float(soil_moisture)) \
                .field("soil_pH", float(soil_pH)) \
                .field("soil_conductivity", float(soil_conductivity)) \
                .field("nitrogen", float(nitrogen)) \
                .field("phosphorus", float(phosphorus)) \
                .field("potassium", float(potassium)) \
                .time(datetime.utcnow())

            point_radiation = Point("radiation_metrics") \
                .tag("station", str(STATION)) \
                .field("irradiation", float(irradiation)) \
                .field("uv_index", float(uv_index)) \
                .time(datetime.utcnow())
            
            point_weather = Point("weather_metrics") \
                .tag("station", str(STATION)) \
                .field("weather_temperature", float(weather_temp)) \
                .field("weather_humidity", float(weather_hum)) \
                .field("weather_pressure", float(weather_pressure)) \
                .field("weather_wind_direction", float(weather_wind_dir)) \
                .field("weather_wind_speed", float(weather_wind_speed)) \
                .field("weather_pm25", float(weather_pm2)) \
                .field("weather_pm10", float(weather_pm10)) \
                .field("weather_noise", float(weather_noise)) \
                .time(datetime.utcnow())

            write_api.write(
                bucket=INFLUX_BUCKET,
                org=INFLUX_ORG,
                record=[
                    point_env,
                    point_water,
                    point_soil,
                    point_radiation,
                    point_weather
                ]
                
            )

            print(f"[{current_time}] ✅ Sensors Written")

        except Exception as e:

            print("❌ ERROR:", e)

        time.sleep(10)