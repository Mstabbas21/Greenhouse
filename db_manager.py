#!/usr/bin/env python3
"""
SQLite Database Management Tool - Enhanced (Fixed Encoding)
Monitor and manage your sensor data with organized exports and parameter selection
"""

import sqlite3
import os
from datetime import datetime
import csv

# Fix encoding issues on Windows
import sys
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

DB_FILE = "sensor_data_buffer.db"

# Available measurements from your sensor system
MEASUREMENTS = {
    "environment_metrics": ["temperature_air", "humidity_air", "oxygen_concentration"],
    "water_quality_metrics": ["water_temperature", "water_quality_temperature", "pH", "EC", "TDS", "salinity", "dissolved_oxygen", "DO_main", "turbidity", "ORP"],
    "soil_metrics": ["soil_temperature", "soil_moisture", "soil_pH", "soil_conductivity", "nitrogen", "phosphorus", "potassium"],
    "radiation_metrics": ["irradiation", "uv_index"],
    "weather_metrics": ["weather_temperature", "weather_humidity", "weather_pressure", "weather_wind_direction", "weather_wind_speed", "weather_pm25", "weather_pm10", "weather_noise"]
}

def check_database_exists():
    """Check if database file exists"""
    if os.path.exists(DB_FILE):
        size_kb = os.path.getsize(DB_FILE) / 1024
        print(f"[OK] Database exists: {DB_FILE}")
        print(f"   Size: {size_kb:.2f} KB ({size_kb/1024:.2f} MB)")
        return True
    else:
        print(f"[ERROR] Database not found: {DB_FILE}")
        return False

def get_stats():
    """Get database statistics"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM sensor_readings")
        total = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM sensor_readings WHERE synced = 0")
        unsynced = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM sensor_readings WHERE synced = 1")
        synced = cursor.fetchone()[0]
        
        conn.close()
        
        return {'total': total, 'unsynced': unsynced, 'synced': synced}
    except Exception as e:
        print(f"[ERROR] Error: {e}")
        return None

def show_stats():
    """Display database statistics"""
    if not check_database_exists():
        return
    
    stats = get_stats()
    if stats:
        print(f"\n[STATS] Database Statistics:")
        print(f"   Total readings: {stats['total']:,}")
        print(f"   Synced to cloud: {stats['synced']:,} [OK]")
        print(f"   Waiting to sync: {stats['unsynced']:,} [PENDING]")
        
        if stats['total'] > 0:
            sync_percent = (stats['synced'] / stats['total']) * 100
            print(f"   Sync progress: {sync_percent:.1f}%")

def show_measurements():
    """Show readings by measurement type"""
    if not check_database_exists():
        return
    
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute("""
        SELECT measurement, COUNT(*) as count 
        FROM sensor_readings 
        GROUP BY measurement 
        ORDER BY count DESC
        """)
        
        rows = cursor.fetchall()
        conn.close()
        
        if rows:
            print(f"\n[DATA] Readings by Measurement Type:")
            print(f"{'Measurement':<35} {'Count':>10}")
            print("-" * 47)
            for measurement, count in rows:
                print(f"{measurement:<35} {count:>10}")
        else:
            print("[ERROR] No data found")
    except Exception as e:
        print(f"[ERROR] Error: {e}")

def show_recent(limit=10):
    """Show recent sensor readings"""
    if not check_database_exists():
        return
    
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute(f"""
        SELECT timestamp, measurement, field_name, value, synced
        FROM sensor_readings 
        ORDER BY id DESC 
        LIMIT {limit}
        """)
        
        rows = cursor.fetchall()
        conn.close()
        
        if rows:
            print(f"\n[DATA] Recent {limit} Readings:")
            print(f"{'Timestamp':<25} {'Measurement':<25} {'Field':<25} {'Value':>10} {'Status':>8}")
            print("-" * 95)
            for timestamp, measurement, field_name, value, synced in rows:
                ts_short = timestamp[:19]
                status = "[OK]" if synced == 1 else "[PENDING]"
                print(f"{ts_short:<25} {measurement:<25} {field_name:<25} {value:>10.2f} {status:>8}")
        else:
            print("[ERROR] No data found")
    except Exception as e:
        print(f"[ERROR] Error: {e}")

def show_unsynced(limit=20):
    """Show unsynced readings"""
    if not check_database_exists():
        return
    
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute(f"""
        SELECT id, timestamp, measurement, field_name, value
        FROM sensor_readings 
        WHERE synced = 0
        ORDER BY timestamp DESC
        LIMIT {limit}
        """)
        
        rows = cursor.fetchall()
        conn.close()
        
        if rows:
            print(f"\n[PENDING] Unsynced Readings (waiting to be sent to InfluxDB):")
            print(f"   Total waiting: {len(rows)}")
            print(f"\n{'ID':>5} {'Timestamp':<25} {'Measurement':<25} {'Field':<25} {'Value':>10}")
            print("-" * 95)
            for id, timestamp, measurement, field_name, value in rows:
                ts_short = timestamp[:19]
                print(f"{id:>5} {ts_short:<25} {measurement:<25} {field_name:<25} {value:>10.2f}")
        else:
            print("[OK] No unsynced readings - all data is synced!")
    except Exception as e:
        print(f"[ERROR] Error: {e}")

def backup_database():
    """Create a backup of the database"""
    if not check_database_exists():
        return
    
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = f"sensor_data_buffer_backup_{timestamp}.db"
        
        with open(DB_FILE, 'rb') as src:
            with open(backup_file, 'wb') as dst:
                dst.write(src.read())
        
        size_kb = os.path.getsize(backup_file) / 1024
        print(f"[OK] Backup created: {backup_file}")
        print(f"   Size: {size_kb:.2f} KB")
    except Exception as e:
        print(f"[ERROR] Error: {e}")

# ============================================================================
# NEW: ORGANIZED CSV EXPORT WITH PARAMETER SELECTION
# ============================================================================

def show_measurement_menu():
    """Display available measurements for selection"""
    print("\n" + "="*60)
    print("Select Measurements to Export")
    print("="*60)
    print("\nAvailable Measurements:")
    
    measurement_list = list(MEASUREMENTS.keys())
    
    for i, measurement in enumerate(measurement_list, 1):
        field_count = len(MEASUREMENTS[measurement])
        print(f"{i}. {measurement} ({field_count} fields)")
    
    print(f"{len(measurement_list) + 1}. All measurements")
    print("0. Cancel")
    
    return measurement_list

def select_measurements():
    """Let user select which measurements to export"""
    measurement_list = show_measurement_menu()
    
    choice = input("\nSelect option (0-{}): ".format(len(measurement_list) + 1)).strip()
    
    if choice == "0":
        return None
    elif choice == str(len(measurement_list) + 1):
        return list(MEASUREMENTS.keys())
    elif choice.isdigit() and 1 <= int(choice) <= len(measurement_list):
        return [measurement_list[int(choice) - 1]]
    else:
        print("[ERROR] Invalid option")
        return None

def export_organized_csv():
    """Export data to organized CSV file with selected parameters"""
    if not check_database_exists():
        return
    
    selected = select_measurements()
    if not selected:
        return
    
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_file = f"sensor_export_organized_{timestamp}.csv"
        
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        # Build query for selected measurements
        placeholders = ','.join(['?' for _ in selected])
        query = f"""
        SELECT timestamp, measurement, field_name, value, synced
        FROM sensor_readings 
        WHERE measurement IN ({placeholders})
        ORDER BY timestamp DESC, measurement, field_name
        """
        
        cursor.execute(query, selected)
        rows = cursor.fetchall()
        conn.close()
        
        if not rows:
            print("[ERROR] No data found for selected parameters")
            return
        
        # Create organized CSV with headers and formatting
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            # Header section
            writer.writerow([])
            writer.writerow(["SMART AGRICULTURE SYSTEM - SENSOR DATA EXPORT"])
            writer.writerow(["="*80])
            writer.writerow([f"Export Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"])
            writer.writerow([f"Selected Measurements: {', '.join(selected)}"])
            writer.writerow([f"Total Records: {len(rows)}"])
            writer.writerow([])
            
            # Column headers
            writer.writerow(["Timestamp", "Measurement Type", "Sensor Field", "Value", "Sync Status"])
            writer.writerow(["="*25, "="*35, "="*30, "="*15, "="*15])
            
            # Data grouped by measurement
            current_measurement = None
            for timestamp, measurement, field_name, value, synced in rows:
                # Add separator between measurement types
                if current_measurement != measurement and current_measurement is not None:
                    writer.writerow(["-"*25, "-"*35, "-"*30, "-"*15, "-"*15])
                
                current_measurement = measurement
                sync_status = "Synced" if synced == 1 else "Pending"
                writer.writerow([
                    timestamp[:19],  # Date and time only
                    measurement,
                    field_name,
                    f"{value:.2f}",
                    sync_status
                ])
            
            # Footer
            writer.writerow([])
            writer.writerow(["End of Report"])
            writer.writerow([f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"])
        
        print(f"\n[OK] Organized CSV exported!")
        print(f"   File: {csv_file}")
        print(f"   Records: {len(rows)}")
        print(f"   Measurements: {', '.join(selected)}")
        
    except Exception as e:
        print(f"[ERROR] Error: {e}")

def export_by_measurement():
    """Export data grouped by measurement type to separate files"""
    if not check_database_exists():
        return
    
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        # Get all unique measurements
        cursor.execute("SELECT DISTINCT measurement FROM sensor_readings ORDER BY measurement")
        measurements = [row[0] for row in cursor.fetchall()]
        
        if not measurements:
            print("[ERROR] No data found")
            conn.close()
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        files_created = []
        
        for measurement in measurements:
            cursor.execute("""
            SELECT timestamp, field_name, value, synced
            FROM sensor_readings 
            WHERE measurement = ?
            ORDER BY timestamp DESC
            """, (measurement,))
            
            rows = cursor.fetchall()
            
            if rows:
                # Create separate CSV for each measurement
                safe_name = measurement.replace("_", "")
                csv_file = f"sensor_{safe_name}_{timestamp}.csv"
                
                with open(csv_file, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    
                    # Header
                    writer.writerow([])
                    writer.writerow([f"Measurement: {measurement}"])
                    writer.writerow(["="*80])
                    writer.writerow([f"Export Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"])
                    writer.writerow([f"Total Records: {len(rows)}"])
                    writer.writerow([])
                    
                    # Column headers
                    writer.writerow(["Timestamp", "Sensor Field", "Value", "Sync Status"])
                    writer.writerow(["="*25, "="*30, "="*15, "="*15])
                    
                    # Data
                    for ts, field_name, value, synced in rows:
                        sync_status = "Synced" if synced == 1 else "Pending"
                        writer.writerow([
                            ts[:19],
                            field_name,
                            f"{value:.2f}",
                            sync_status
                        ])
                    
                    writer.writerow([])
                    writer.writerow([f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"])
                
                files_created.append(csv_file)
        
        conn.close()
        
        print(f"\n[OK] CSV files created by measurement type!")
        for csv_file in files_created:
            print(f"   - {csv_file}")
        
    except Exception as e:
        print(f"[ERROR] Error: {e}")

def export_to_csv():
    """Export all data to organized CSV file"""
    if not check_database_exists():
        return
    
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_file = f"sensor_export_all_{timestamp}.csv"
        
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute("SELECT timestamp, measurement, field_name, value, synced FROM sensor_readings ORDER BY timestamp DESC")
        rows = cursor.fetchall()
        
        conn.close()
        
        if not rows:
            print("[ERROR] No data found")
            return
        
        # Create organized CSV
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            # Header section
            writer.writerow([])
            writer.writerow(["SMART AGRICULTURE SYSTEM - COMPLETE DATA EXPORT"])
            writer.writerow(["="*80])
            writer.writerow([f"Export Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"])
            writer.writerow([f"Total Records: {len(rows)}"])
            writer.writerow([])
            
            # Column headers
            writer.writerow(["Timestamp", "Measurement Type", "Sensor Field", "Value", "Sync Status"])
            writer.writerow(["="*25, "="*35, "="*30, "="*15, "="*15])
            
            # Data
            current_measurement = None
            for timestamp, measurement, field_name, value, synced in rows:
                if current_measurement != measurement and current_measurement is not None:
                    writer.writerow(["-"*25, "-"*35, "-"*30, "-"*15, "-"*15])
                
                current_measurement = measurement
                sync_status = "Synced" if synced == 1 else "Pending"
                writer.writerow([
                    timestamp[:19],
                    measurement,
                    field_name,
                    f"{value:.2f}",
                    sync_status
                ])
            
            writer.writerow([])
            writer.writerow(["End of Report"])
            writer.writerow([f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"])
        
        print(f"\n[OK] All data exported!")
        print(f"   File: {csv_file}")
        print(f"   Records: {len(rows)}")
        
    except Exception as e:
        print(f"[ERROR] Error: {e}")

def clear_database():
    """Clear all data from database"""
    if not check_database_exists():
        return
    
    response = input("\n[WARNING] This will DELETE ALL data!\n   Type 'YES' to confirm: ")
    
    if response == "YES":
        try:
            conn = sqlite3.connect(DB_FILE)
            cursor = conn.cursor()
            cursor.execute("DELETE FROM sensor_readings")
            conn.commit()
            conn.close()
            print("[OK] Database cleared!")
        except Exception as e:
            print(f"[ERROR] Error: {e}")
    else:
        print("[CANCELLED] Operation cancelled")

def optimize_database():
    """Optimize database"""
    if not check_database_exists():
        return
    
    try:
        print("[INFO] Optimizing database...")
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("VACUUM")
        conn.close()
        
        size_kb = os.path.getsize(DB_FILE) / 1024
        print(f"[OK] Database optimized!")
        print(f"   New size: {size_kb:.2f} KB")
    except Exception as e:
        print(f"[ERROR] Error: {e}")

def show_menu():
    """Display menu"""
    print("\n" + "="*60)
    print("SQLite Database Management Tool - Enhanced")
    print("="*60)
    print("\n1. [STATS] Show database statistics")
    print("2. [DATA] Show readings by measurement type")
    print("3. [DATA] Show recent readings")
    print("4. [PENDING] Show unsynced readings")
    print("5. [BACKUP] Backup database")
    print("6. [EXPORT] Export all data (organized CSV)")
    print("7. [EXPORT] Export selected parameters (organized CSV)")
    print("8. [EXPORT] Export by measurement type (separate files)")
    print("9. [TOOLS] Optimize database")
    print("10. [WARNING] Clear all data")
    print("0. [EXIT] Exit")
    print("\n" + "="*60)

def main():
    """Main menu loop"""
    while True:
        show_menu()
        choice = input("\nSelect option (0-10): ").strip()
        
        if choice == "1":
            show_stats()
        elif choice == "2":
            show_measurements()
        elif choice == "3":
            limit = input("Show how many? (default 10): ").strip()
            limit = int(limit) if limit.isdigit() else 10
            show_recent(limit)
        elif choice == "4":
            limit = input("Show how many? (default 20): ").strip()
            limit = int(limit) if limit.isdigit() else 20
            show_unsynced(limit)
        elif choice == "5":
            backup_database()
        elif choice == "6":
            export_to_csv()
        elif choice == "7":
            export_organized_csv()
        elif choice == "8":
            export_by_measurement()
        elif choice == "9":
            optimize_database()
        elif choice == "10":
            clear_database()
        elif choice == "0":
            print("\n[OK] Goodbye!\n")
            break
        else:
            print("[ERROR] Invalid option")

if __name__ == "__main__":
    main()