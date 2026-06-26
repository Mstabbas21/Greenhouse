@echo off
REM ============================================================
REM Smart Agriculture System - Windows Batch Runner
REM Copy this file to your project folder and double-click it
REM ============================================================

cls
echo.
echo ============================================================
echo Smart Agriculture System - Starting...
echo ============================================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found!
    echo Please install Python 3.8 or higher from python.org
    echo Then run this batch file again.
    pause
    exit /b 1
)

REM Check if main.py exists
if not exist "main.py" (
    echo ERROR: main.py not found in this folder!
    echo Please copy this batch file to your project folder.
    pause
    exit /b 1
)

REM Check if reading_sensors.py exists
if not exist "reading_sensors.py" (
    echo ERROR: reading_sensors.py not found!
    echo Checking for reading_offline_online.py...
    if exist "reading_offline_online.py" (
        echo Found reading_offline_online.py
        echo Renaming to reading_sensors.py...
        ren reading_offline_online.py reading_sensors.py
    ) else (
        echo ERROR: Neither file found!
        pause
        exit /b 1
    )
)

echo Checking dependencies...
REM Check required packages
python -c "import influxdb_client" >nul 2>&1
if errorlevel 1 (
    echo.
    echo Installing required packages...
    echo (This may take a minute on first run)
    echo.
    pip install influxdb-client requests pyserial pymodbus flask flask-cors waitress -q
    if errorlevel 1 (
        echo ERROR: Failed to install dependencies
        echo Please run: pip install influxdb-client requests pyserial pymodbus flask flask-cors waitress
        pause
        exit /b 1
    )
)

echo ============================================================
echo All systems ready!
echo ============================================================
echo.
echo Starting Smart Agriculture System...
echo.
echo Press Ctrl+C to stop the system
echo.
echo ============================================================
echo.

REM Run the main application
python main.py

REM If script exits, pause so user can see the output
echo.
echo System stopped
pause