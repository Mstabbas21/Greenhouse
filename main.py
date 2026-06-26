from threading import Thread
from writting_actuator import start_flask_api, start_output_reader
#from reading_sensors import start_sensor_logger
from reading_sensor_enhanced import start_sensor_logger

if __name__ == "__main__":
    Thread(target=start_output_reader, daemon=True).start()
    Thread(target=start_sensor_logger, daemon=True).start()

    # Flask يبقى بالـ main thread
    start_flask_api()