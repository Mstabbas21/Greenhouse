1
# 🌿 Greenhouse Backend System (V1)

An automated backend system designed for smart agriculture monitoring. This system communicates with field PLCs via **Modbus**, handles local data buffering using **SQLite**, and synchronizes real-time metrics into **InfluxDB** cloud. It also features automated daily summary reporting and data export functionalities.

---

## 🚀 Features
* **PLC Data Logging:** Real-time communication via Modbus protocol (`config_plc.py`).
* **Secure Storage:** Cloud sync with InfluxDB (`config_influx_env.py`) backed by local SQLite buffering (`db_manager.py`).
* **Automated Emailer:** Sends daily generated Excel/CSV reports using secure SMTP (`daily_csv_emailer.py`).
* **Diagnostics:** Internal tools for system and actuator monitoring.

---

## 🛠️ Prerequisites & Installation

### 1. Clone the Repository

git clone [https://github.com/Mstabbas21/Greenhouse.git](https://github.com/Mstabbas21/Greenhouse.git)
cd Greenhouse

2 Set Up a Virtual Environment (Recommended)
python -m venv venv
# Activate on Windows:
.\venv\Scripts\activate
3. Install Dependencies

pip install -r requirements.txt


4 Configuration (.env Setup)
Open the .env file and fill in your credentials safely:

InfluxDB: URL, Token, Organization, and Bucket names.

PLC Setup: IP Address, Port, and Modbus registers.

Email Settings: SMTP configurations and receiver list.




How to Run
confirm you in venv to run this project 
python main.py

and thank you  to your listen  






