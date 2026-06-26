import serial
import threading
import time

PORT = "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"
STATION = 1

plc_lock = threading.Lock()
_ser = None

def get_serial():
    global _ser

    if _ser is None or not _ser.is_open:
        _ser = serial.Serial(
            port=PORT,
            baudrate=9600,
            bytesize=7,
            parity="E",
            stopbits=1,
            timeout=1.5
        )
        time.sleep(0.2)

    return _ser

def lrc_modbus_ascii(byte_list):
    s = sum(byte_list) & 0xFF
    return (-s) & 0xFF

def send_ascii_request(pdu):
    with plc_lock:
        ser = get_serial()

        lrc = lrc_modbus_ascii(pdu)
        frame = ":" + "".join(f"{b:02X}" for b in pdu + [lrc]) + "\r\n"

        ser.reset_input_buffer()
        ser.write(frame.encode("ascii"))

        resp = ser.read_until(b"\n", 256)

    if not resp:
        raise TimeoutError("No response from PLC")

    return parse_ascii_response(resp)

def parse_ascii_response(resp):
    start = resp.find(b":")
    if start < 0:
        raise ValueError(f"Invalid response: {resp!r}")

    line = resp[start:].split(b"\n", 1)[0].strip().rstrip(b"\r")
    hex_part = line[1:].decode("ascii")
    data = bytes.fromhex(hex_part)

    body = data[:-1]
    recv_lrc = data[-1]

    if lrc_modbus_ascii(list(body)) != recv_lrc:
        raise ValueError("LRC mismatch")

    if body[1] & 0x80:
        raise RuntimeError(f"PLC Modbus error: {body[2]}")

    return body

def d_to_protocol_addr(d_number):
    return 0x1000 + int(d_number)

def read_d_register(d_number):
    addr = d_to_protocol_addr(d_number)

    pdu = [
        STATION,
        0x03,
        (addr >> 8) & 0xFF,
        addr & 0xFF,
        0x00,
        0x01
    ]

    body = send_ascii_request(pdu)

    data_bytes = body[3:5]
    return (data_bytes[0] << 8) | data_bytes[1]

def read_coils(start_addr, count):
    pdu = [
        STATION,
        0x01,
        (start_addr >> 8) & 0xFF,
        start_addr & 0xFF,
        (count >> 8) & 0xFF,
        count & 0xFF
    ]

    body = send_ascii_request(pdu)

    byte_count = body[2]
    data_bytes = body[3:3 + byte_count]

    bits = []

    for byte in data_bytes:
        for i in range(8):
            bits.append((byte >> i) & 1)

    return bits[:count]

def write_coil(address, state):
    value = 0xFF00 if state else 0x0000

    pdu = [
        STATION,
        0x05,
        (address >> 8) & 0xFF,
        address & 0xFF,
        (value >> 8) & 0xFF,
        value & 0xFF
    ]

    send_ascii_request(pdu)
    return True

def close_serial():
    global _ser

    if _ser and _ser.is_open:
        _ser.close()