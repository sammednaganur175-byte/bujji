import requests
import serial
import serial.tools.list_ports
import time

def test_usb():
    print("Testing USB connection...")
    ports = serial.tools.list_ports.comports()
    
    for port in ports:
        if 'USB' in port.description or 'CH340' in port.description or 'CP210' in port.description:
            try:
                print(f"Trying {port.device}...")
                ser = serial.Serial(port.device, 115200, timeout=2)
                time.sleep(2)
                ser.write(b"stop\n")
                response = ser.readline().decode().strip()
                print(f"USB Response: {response}")
                ser.close()
                return True
            except Exception as e:
                print(f"USB Error: {e}")
    return False

def test_wifi():
    print("Testing WiFi connection...")
    try:
        response = requests.get("http://192.168.1.100/stop", timeout=5)
        print(f"WiFi Response: {response.status_code} - {response.text}")
        return True
    except Exception as e:
        print(f"WiFi Error: {e}")
        return False

if __name__ == "__main__":
    print("ESP8266 Simple Connection Test")
    print("=" * 35)
    
    usb_ok = test_usb()
    wifi_ok = test_wifi()
    
    print(f"\nResults:")
    print(f"USB: {'✓ Working' if usb_ok else '✗ Failed'}")
    print(f"WiFi: {'✓ Working' if wifi_ok else '✗ Failed'}")
    
    if not usb_ok and not wifi_ok:
        print("\nTroubleshooting steps:")
        print("1. Check ESP8266 is powered and running")
        print("2. Verify WiFi credentials in ESP8266 code")
        print("3. Check if ESP8266 is connected to 'Reels' network")
        print("4. Try connecting ESP8266 via USB cable")