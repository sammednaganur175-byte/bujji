import subprocess
import requests
import socket

def ping_esp():
    try:
        result = subprocess.run(['ping', '-n', '1', '192.168.1.100'], 
                              capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            print("? ESP8266 responds to ping")
            return True
        else:
            print("? ESP8266 does not respond to ping")
            return False
    except:
        print("? Ping failed")
        return False

def check_http():
    try:
        response = requests.get("http://192.168.1.100/stop", timeout=3)
        print(f"? HTTP connection successful: {response.status_code}")
        return True
    except requests.exceptions.ConnectTimeout:
        print("? HTTP connection timeout")
        return False
    except Exception as e:
        print(f"? HTTP error: {e}")
        return False

def scan_network():
    print("Scanning network for ESP8266...")
    base_ip = "192.168.1."
    found_devices = []
    
    for i in range(1, 255):
        ip = base_ip + str(i)
        try:
            result = subprocess.run(['ping', '-n', '1', '-w', '100', ip], 
                                  capture_output=True, text=True)
            if result.returncode == 0:
                found_devices.append(ip)
                print(f"Found device at: {ip}")
        except:
            pass
    
    return found_devices

if __name__ == "__main__":
    print("ESP8266 Network Diagnostics")
    print("=" * 30)
    
    # Check if ESP8266 responds to ping
    if ping_esp():
        # If ping works, check HTTP
        check_http()
    else:
        print("\nScanning network for active devices...")
        devices = scan_network()
        if devices:
            print(f"\nFound {len(devices)} active devices:")
            for device in devices:
                print(f"  - {device}")
        else:
            print("No devices found on network")