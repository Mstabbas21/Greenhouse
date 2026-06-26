from pymodbus.client.sync import ModbusSerialClient

PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"   

configs = [
    ("ASCII_7E1", "ascii", 7, "E", 1),
    ("RTU_8N1",   "rtu",   8, "N", 1),
    ("RTU_8E1",   "rtu",   8, "E", 1),
    ("ASCII_7N1", "ascii", 7, "N", 1),
]

for name, method, bytesize, parity, stopbits in configs:
    print("\nTesting:", name)

    client = ModbusSerialClient(
        method=method,
        port=PORT,
        baudrate=9600,
        bytesize=bytesize,
        parity=parity,
        stopbits=stopbits,
        timeout=2
    )

    if not client.connect():
        print("❌ Cannot open COM")
        continue

    try:
        r = client.read_coils(1280, 1, unit=1)
        print("Response:", r)

        if not r.isError():
            print("✅ WORKING CONFIG:", name)
            print("Value:", r.bits[0])
            break

    except Exception as e:
        print("Error:", e)

    finally:
        client.close()