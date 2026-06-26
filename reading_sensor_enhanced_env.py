import time
import sqlite3
import csv
import os
import requests
from datetime import datetime
from threading import Lock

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

# ============================================================================
# NEW: LOCAL SQLITE DATABASE FOR DATA PERSISTENCE
# ============================================================================

class LocalDataBuffer:
    """Store sensor readings locally before sending to cloud"""
    
    def __init__(self, db_file='sensor_data_buffer.db'):
        self.db_file = db_file
        self.lock = Lock()
        self.init_database()
    
    def init_database(self):
        """Create SQLite database"""
        try:
            with self.lock:
                conn = sqlite3.connect(self.db_file)
                cursor = conn.cursor()
                
                cursor.execute('''
                CREATE TABLE IF NOT EXISTS sensor_readings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT,
                    measurement TEXT,
                    field_name TEXT,
                    value REAL,
                    synced INTEGER DEFAULT 0,
                    created_at TEXT
                )
                ''')
                
                conn.commit()
                conn.close()
                print("✅ Local buffer initialized: sensor_data_buffer.db")
        except Exception as e:
            print(f"⚠️  Buffer init warning: {e}")
    
    def save_points(self, points_data):
        """Save multiple sensor readings at once"""
        try:
            with self.lock:
                conn = sqlite3.connect(self.db_file)
                cursor = conn.cursor()
                
                timestamp = datetime.utcnow().isoformat()
                created_at = datetime.now().isoformat()
                
                for measurement, fields in points_data.items():
                    for field_name, value in fields.items():
                        cursor.execute('''
                        INSERT INTO sensor_readings 
                        (timestamp, measurement, field_name, value, synced, created_at)
                        VALUES (?, ?, ?, ?, 0, ?)
                        ''', (timestamp, measurement, field_name, value, created_at))
                
                conn.commit()
                conn.close()
                return True
        except Exception as e:
            print(f"⚠️  Error saving to buffer: {e}")
            return False
    
    def get_unsynced_count(self):
        """Get count of unsynced readings"""
        try:
            with self.lock:
                conn = sqlite3.connect(self.db_file)
                cursor = conn.cursor()
                cursor.execute('SELECT COUNT(*) FROM sensor_readings WHERE synced = 0')
                count = cursor.fetchone()[0]
                conn.close()
                return count
        except:
            return 0
    
    def get_unsynced_readings(self, limit=5000):
        """Get all readings not yet synced to cloud"""
        try:
            with self.lock:
                conn = sqlite3.connect(self.db_file)
                cursor = conn.cursor()
                
                cursor.execute('''
                SELECT id, timestamp, measurement, field_name, value
                FROM sensor_readings 
                WHERE synced = 0 
                LIMIT ?
                ''', (limit,))
                
                rows = cursor.fetchall()
                conn.close()
                return rows
        except Exception as e:
            print(f"⚠️  Error getting unsynced: {e}")
            return []
    
    def mark_as_synced(self, reading_ids):
        """Mark readings as successfully synced"""
        try:
            with self.lock:
                conn = sqlite3.connect(self.db_file)
                cursor = conn.cursor()
                
                for reading_id in reading_ids:
                    cursor.execute('UPDATE sensor_readings SET synced = 1 WHERE id = ?', (reading_id,))
                
                conn.commit()
                conn.close()
                return True
        except Exception as e:
            print(f"⚠️  Error marking synced: {e}")
            return False
    
    def get_storage_stats(self):
        """Get storage statistics"""
        try:
            with self.lock:
                conn = sqlite3.connect(self.db_file)
                cursor = conn.cursor()
                
                cursor.execute('SELECT COUNT(*) FROM sensor_readings WHERE synced = 0')
                unsynced = cursor.fetchone()[0]
                
                cursor.execute('SELECT COUNT(*) FROM sensor_readings')
                total = cursor.fetchone()[0]
                
                conn.close()
                
                size_mb = 0
                if os.path.exists(self.db_file):
                    size_mb = os.path.getsize(self.db_file) / (1024*1024)
                
                return {'unsynced': unsynced, 'total': total, 'size_mb': round(size_mb, 2)}
        except:
            return {'unsynced': 0, 'total': 0, 'size_mb': 0}


# ============================================================================
# NEW: CSV BACKUP
# ============================================================================

class CSVExporter:
    """Export sensor data to CSV files"""
    
    def __init__(self, export_dir='data_backups'):
        self.export_dir = export_dir
        if not os.path.exists(export_dir):
            os.makedirs(export_dir)
    
    def export_daily_backup(self, buffer):
        """Create daily CSV backup"""
        try:
            date_str = datetime.now().strftime('%Y%m%d')
            filename = f'{self.export_dir}/daily_backup_{date_str}.csv'
            
            conn = sqlite3.connect(buffer.db_file)
            cursor = conn.cursor()
            cursor.execute('SELECT timestamp, measurement, field_name, value FROM sensor_readings ORDER BY timestamp DESC')
            rows = cursor.fetchall()
            conn.close()
            
            with open(filename, 'w', newline='') as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(['Timestamp', 'Measurement', 'Field', 'Value'])
                writer.writerows(rows)
            
            return True
        except:
            return False


# ============================================================================
# NEW: INTERNET CHECK & SYNC
# ============================================================================

def is_internet_available():
    """Check if internet is available"""
    try:
        requests.get('https://www.google.com', timeout=2)
        return True
    except:
        return False


def sync_to_influxdb(buffer, write_api):
    """Sync buffered data to InfluxDB"""
    
    if not is_internet_available():
        return False
    
    unsynced = buffer.get_unsynced_readings(limit=1000)
    
    if not unsynced:
        return True
    
    synced_ids = []
    
    try:
        for reading in unsynced:
            reading_id, timestamp, measurement, field_name, value = reading
            
            point = Point(measurement) \
                .tag("station", str(STATION)) \
                .field(field_name, float(value)) \
                .time(timestamp)
            
            write_api.write(bucket=INFLUX_BUCKET, org=INFLUX_ORG, record=point)
            synced_ids.append(reading_id)
        
        if synced_ids:
            buffer.mark_as_synced(synced_ids)
            return True
    except:
        pass
    
    return False


# ============================================================================
# EXISTING CODE - MINIMAL CHANGES ONLY
# ============================================================================

def safe_div(value, divider):
    if value is None:
        return 0
    return value / divider


def start_sensor_logger():
    
    # Your existing InfluxDB setup
    influx_client = InfluxDBClient(
        url=INFLUX_URL,
        token=INFLUX_TOKEN,
        org=INFLUX_ORG
    )
    
    write_api = influx_client.write_api(write_options=SYNCHRONOUS)
    
    # NEW: Initialize local buffer and exporter
    buffer = LocalDataBuffer()
    exporter = CSVExporter()
    
    print("✅ Sensor Logger Started (WITH DATA PERSISTENCE)")
    print("📊 Local Storage: sensor_data_buffer.db")
    print("💾 Backups: data_backups/\n")
    
    sync_counter = 0
    backup_counter = 0
    
    while True:
        try:
            current_time = datetime.now().strftime("%H:%M:%S")
            
            # YOUR EXISTING CODE - Read all sensors from PLC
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
            raw_d720 = read_d_register(720)
            raw_d730 = read_d_register(730)
            raw_d740 = read_d_register(740)
            raw_d750 = read_d_register(750)
            raw_d760 = read_d_register(760)
            raw_d770 = read_d_register(770)
            raw_d780 = read_d_register(780)
            raw_d790 = read_d_register(790)
            raw_d800 = read_d_register(800)
            raw_d810 = read_d_register(810)
            raw_d820 = read_d_register(820)

            # Convert values
            DO_main = safe_div(raw_d500, 100.0)
            water_temp = safe_div(raw_d510, 10.0)
            water_quality_temp = safe_div(raw_d550, 10.0)
            pH = safe_div(raw_d560, 100.0)
            EC = safe_div(raw_d570, 1.0)
            TDS = safe_div(raw_d580, 1.0)
            salinity = safe_div(raw_d590, 1.0)
            dissolved_oxygen = safe_div(raw_d600, 100.0)
            turbidity = safe_div(raw_d610, 10.0)
            orp = safe_div(raw_d620, 10)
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
            weather_temp = safe_div(raw_d720, 1000)
            weather_hum = safe_div(raw_d730, 1000)
            weather_pressure = safe_div(raw_d740, 1000)
            weather_wind_dir = safe_div(raw_d750, 1000)
            weather_wind_speed = safe_div(raw_d760, 1000)
            weather_pm2 = safe_div(raw_d770, 1000)
            weather_pm10 = safe_div(raw_d780, 1000)
            weather_noise = safe_div(raw_d790, 1000)
            in_temperature = safe_div(raw_d800,100)
            in_humidity = safe_div(raw_d810,100)
            co2=raw_d820

            # NEW: Save all readings to LOCAL BUFFER FIRST (CRITICAL!)
            points_data = {
                "environment_metrics": {
                    "temperature_air": temperature_air,
                    "humidity_air": humidity_air,
                    "indoor temperature":in_temperature,
                    "indoor humidity":in_humidity,
                    "oxygen_concentration": oxygen,
                    "CO2":co2
                },
                "water_quality_metrics": {
                    "water_temperature": water_temp,
                    "water_quality_temperature": water_quality_temp,
                    "pH": pH,
                    "EC": EC,
                    "TDS": TDS,
                    "salinity": salinity,
                    "dissolved_oxygen": dissolved_oxygen,
                    "DO_main": DO_main,
                    "turbidity": turbidity,
                    "ORP": orp
                },
                "soil_metrics": {
                    "soil_temperature": soil_temperature,
                    "soil_moisture": soil_moisture,
                    "soil_pH": soil_pH,
                    "soil_conductivity": soil_conductivity,
                    "nitrogen": nitrogen,
                    "phosphorus": phosphorus,
                    "potassium": potassium
                },
                "radiation_metrics": {
                    "irradiation": irradiation,
                    "UV index":uv_index
                },
                "weather_metrics": {
                    "weather_temperature": weather_temp,
                    "weather_humidity": weather_hum,
                    "weather_pressure": weather_pressure,
                    "weather_wind_direction": weather_wind_dir,
                    "weather_wind_speed": weather_wind_speed,
                    "weather_pm25": weather_pm2,
                    "weather_pm10": weather_pm10,
                    "weather_noise": weather_noise
                }
            }
            
            # Save to local buffer
            buffer.save_points(points_data)
            
            # Also create Point objects for InfluxDB (keep your original structure)
            point_env = Point("environment_metrics") \
                .tag("station", str(STATION)) \
                .field("temperature_air", float(temperature_air)) \
                .field("humidity_air", float(humidity_air)) \
                .field("indoor temperature", float(in_temperature)) \
                .field("indoor humidity", float(in_humidity)) \
                .field("oxygen_concentration", float(oxygen)) \
                .field("CO2", float(co2)) \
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

            # Try to send to InfluxDB (your original code)
            try:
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
                print(f"[{current_time}] ✅ Data sent to InfluxDB")
            except Exception as e:
                print(f"[{current_time}] ⚠️  InfluxDB send failed: {str(e)[:50]}")
            
            # NEW: Sync buffered data every 6 cycles (60 seconds)
            sync_counter += 1
            if sync_counter >= 6:
                unsynced_count = buffer.get_unsynced_count()
                if unsynced_count > 0:
                    if sync_to_influxdb(buffer, write_api):
                        print(f"[{current_time}] 📡 Synced {unsynced_count} buffered readings")
                sync_counter = 0
            
            # NEW: Daily backup
            backup_counter += 1
            if backup_counter >= 8640:  # ~24 hours (10s × 8640 = 86400s)
                exporter.export_daily_backup(buffer)
                stats = buffer.get_storage_stats()
                print(f"[{current_time}] 💾 Daily backup | Buffer: {stats['unsynced']} unsynced, {stats['total']} total, {stats['size_mb']}MB")
                backup_counter = 0

        except Exception as e:
            print(f"[{current_time}] ❌ ERROR: {e}")

        time.sleep(10)