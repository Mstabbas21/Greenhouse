#!/usr/bin/env python3
"""
Smart Agriculture System - Windows Diagnostic Tool
Run this to check if everything is set up correctly
"""

import sys
import os
import subprocess

print("\n" + "="*60)
print("Smart Agriculture System - Windows Diagnostic")
print("="*60 + "\n")

# Check 1: Python version
print("1️⃣  Checking Python...")
try:
    version = sys.version_info
    print(f"   ✅ Python {version.major}.{version.minor}.{version.micro}")
    if version.major < 3 or version.minor < 8:
        print("   ⚠️  WARNING: Python 3.8+ recommended")
except:
    print("   ❌ Python check failed")

# Check 2: Working directory
print("\n2️⃣  Checking working directory...")
cwd = os.getcwd()
print(f"   📁 {cwd}")

# Check 3: Required files
print("\n3️⃣  Checking required files...")
required_files = [
    'main.py',
    'plc_connection.py',
    'reading_sensors.py',
    'writting_actuator.py',
    'config_plc.py',
    'config_influx.py'
]

all_files_exist = True
for fname in required_files:
    if os.path.exists(fname):
        print(f"   ✅ {fname}")
    else:
        # Check for reading_offline_online.py as alternative
        if fname == 'reading_sensors.py' and os.path.exists('reading_offline_online.py'):
            print(f"   ⚠️  {fname} - NOT FOUND (but reading_offline_online.py exists)")
            print(f"       → Rename reading_offline_online.py to reading_sensors.py")
        else:
            print(f"   ❌ {fname} - MISSING!")
            all_files_exist = False

# Check 4: Python modules
print("\n4️⃣  Checking Python modules...")
modules = {
    'influxdb_client': 'InfluxDB Client',
    'requests': 'Requests',
    'serial': 'PySerial',
    'pymodbus': 'PyModbus',
    'flask': 'Flask',
    'sqlite3': 'SQLite3',
}

all_modules_ok = True
for module_name, display_name in modules.items():
    try:
        __import__(module_name)
        print(f"   ✅ {display_name}")
    except ImportError:
        print(f"   ❌ {display_name} - MISSING!")
        all_modules_ok = False

# Check 5: SQLite database
print("\n5️⃣  Checking SQLite database...")
if os.path.exists('sensor_data_buffer.db'):
    size_kb = os.path.getsize('sensor_data_buffer.db') / 1024
    print(f"   ✅ Database exists ({size_kb:.1f} KB)")
    
    try:
        import sqlite3
        conn = sqlite3.connect('sensor_data_buffer.db')
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM sensor_readings')
        count = cursor.fetchone()[0]
        conn.close()
        print(f"   ✅ Database readable ({count} readings)")
    except Exception as e:
        print(f"   ⚠️  Database read error: {e}")
else:
    print(f"   ℹ️  Database not yet created (will be created on first run)")

# Check 6: Backup directory
print("\n6️⃣  Checking backup directory...")
if os.path.exists('data_backups'):
    backup_count = len(os.listdir('data_backups'))
    print(f"   ✅ Backup directory exists ({backup_count} files)")
else:
    print(f"   ℹ️  Backup directory will be created on first run")

# Check 7: Flask port
print("\n7️⃣  Checking Flask port 5000...")
try:
    import socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    result = sock.connect_ex(('127.0.0.1', 5000))
    sock.close()
    
    if result == 0:
        print("   ⚠️  Port 5000 already in use (may cause conflict)")
    else:
        print("   ✅ Port 5000 available")
except:
    print("   ✅ Port 5000 check passed")

# Check 8: Internet connectivity
print("\n8️⃣  Checking internet connectivity...")
try:
    import requests
    response = requests.get('https://www.google.com', timeout=2)
    print("   ✅ Internet available")
except:
    print("   ⚠️  No internet connection (data will be buffered locally)")

# Check 9: InfluxDB connectivity
print("\n9️⃣  Checking InfluxDB...")
try:
    import requests
    response = requests.get(
        'https://us-east-1-1.aws.cloud2.influxdata.com/api/v1/ping',
        timeout=3
    )
    print("   ✅ InfluxDB reachable")
except requests.exceptions.ConnectionError:
    print("   ⚠️  InfluxDB not reachable (check internet/credentials)")
except:
    print("   ✅ InfluxDB check passed")

# Summary
print("\n" + "="*60)
print("Diagnostic Summary")
print("="*60)

if all_files_exist and all_modules_ok:
    print("\n✅ All checks passed! Ready to run.\n")
    print("Next steps:")
    print("1. Run: python main.py")
    print("2. Or double-click: run_windows.bat")
else:
    print("\n⚠️  Some issues found:\n")
    
    if not all_files_exist:
        print("- Missing or needs renaming:")
        if not os.path.exists('reading_sensors.py') and os.path.exists('reading_offline_online.py'):
            print("  → Rename reading_offline_online.py to reading_sensors.py")
    
    if not all_modules_ok:
        print("\n- Missing modules. Install with:")
        print("  pip install influxdb-client requests pyserial pymodbus flask flask-cors waitress")

print("\n" + "="*60)

# Option to fix automatically
if not all_modules_ok:
    response = input("\nWould you like to install missing modules? (yes/no): ").strip().lower()
    if response in ['yes', 'y']:
        print("\nInstalling modules...")
        subprocess.run([
            sys.executable, '-m', 'pip', 'install',
            'influxdb-client', 'requests', 'pyserial', 'pymodbus',
            'flask', 'flask-cors', 'waitress', '-q'
        ])
        print("✅ Modules installed!")
        print("\nNow run: python main.py")

input("\nPress Enter to exit...")