import os
import time
import requests
import serial
import serial.tools.list_ports

import speech_recognition as sr
from google import genai
from google.genai import types
from gtts import gTTS
from pygame import mixer
import cv2

# Connection Configuration
ser = None
esp_port = None
wifi_mode = False
ESP8266_IP = "192.168.1.100"
ESP8266_URL = f"http://{ESP8266_IP}"

# Initialize USB Serial Connection
def init_usb():
    global ser, esp_port
    print("Scanning for ESP8266 on USB ports...")
    ports = serial.tools.list_ports.comports()
    
    if not ports:
        print("ERROR: NO USB DEVICES FOUND")
        return False
    
    print("Available USB ports:")
    for port in ports:
        print(f"  - {port.device}: {port.description}")
        
    for port in ports:
        if 'USB' in port.description or 'CH340' in port.description or 'CP210' in port.description or 'Arduino' in port.description:
            try:
                print(f"Trying to connect to {port.device}...")
                ser = serial.Serial(port.device, 115200, timeout=1)
                time.sleep(2)
                ser.write(b"test\n")
                esp_port = port.device
                print(f"ESP8266 CONNECTED - Port: {port.device}")
                return True
            except Exception as e:
                print(f"Failed on {port.device}: {e}")
    
    print("ERROR: ESP8266 NOT FOUND on any USB port")
    return False

# Check USB connection status
def check_connection_status():
    if wifi_mode:
        try:
            response = requests.get(f"{ESP8266_URL}/stop", timeout=1)
            print(f"ESP8266 STATUS: WiFi CONNECTED at {ESP8266_IP}")
            return True
        except:
            print(f"ESP8266 STATUS: WiFi NOT RESPONDING at {ESP8266_IP}")
            return False
    elif ser and ser.is_open:
        print(f"ESP8266 STATUS: USB CONNECTED on {esp_port}")
        return True
    else:
        print("ESP8266 STATUS: NOT CONNECTED")
        return False

# Initialize Clients and Mixer
try:
    # Set your Google API key here or as environment variable
    api_key = os.getenv('GOOGLE_API_KEY')  # Set this in your environment
    if not api_key:
        print("WARNING: GOOGLE_API_KEY not set. Gemini features may not work.")
    
    client = genai.Client(api_key=api_key) if api_key else None
    mixer.init()
    if not init_usb():
        print("USB connection failed. Switching to WiFi mode...")
        wifi_mode = True
        print(f"WiFi mode active. ESP8266 should be at {ESP8266_IP}")
except Exception as e:
    print(f"Initialization Error: {e}")
    raise SystemExit

r = sr.Recognizer()
mic = sr.Microphone()

# ===== Motor Functions via ESP8266 ===== #
def send_command(cmd):
    if wifi_mode:
        try:
            response = requests.get(f"{ESP8266_URL}/{cmd}", timeout=2)
            print(f"WiFi Command: {cmd} -> {response.status_code}")
            return response.status_code == 200
        except Exception as e:
            print(f"WiFi Error: {e}")
            return False
    elif ser and ser.is_open:
        try:
            ser.write(f"{cmd}\n".encode())
            response = ser.readline().decode().strip()
            print(f"USB Command: {cmd} -> {response}")
            return response == "OK"
        except Exception as e:
            print(f"USB Error: {e}")
            return False
    else:
        print("ERROR: No connection to ESP8266")
        return False

def stop():
    send_command("stop")

def forward():
    print("Moving Forward")
    send_command("forward")

def backward():
    print("Moving Backward")
    send_command("backward")

def left():
    print("Turning Left")
    send_command("left")

def right():
    print("Turning Right")
    send_command("right")

def rotate_in_place(step_time=0.4):
    print("Rotating in place for explore step...")
    send_command("rotate")
    time.sleep(step_time)
    stop()


# ===== Camera / Explore Helpers ===== #
def capture_image(index: int):
    # Try different camera indices
    for cam_index in [0, 1, 2]:
        cap = cv2.VideoCapture(cam_index)
        if cap.isOpened():
            break
        cap.release()
    else:
        print("Camera Error: cannot open any camera")
        return None

    ret, frame = cap.read()
    cap.release()

    if not ret:
        print("Camera Error: cannot read frame")
        return None

    filename = f"explore_{index}.jpg"
    cv2.imwrite(filename, frame)
    print(f"Captured image: {filename}")
    return filename


def explore_mode():
    speak_text("Starting explore mode. Please wait while I scan the surroundings.")
    stop()

    image_paths = []

    for i in range(8):
        rotate_in_place(step_time=0.4)
        time.sleep(2.0)
        img_path = capture_image(i)
        if img_path:
            image_paths.append(img_path)

    if not image_paths:
        speak_text("I could not capture any images. Please check the camera.")
        return

    parts = []
    for path in image_paths:
        try:
            with open(path, "rb") as f:
                image_bytes = f.read()
            parts.append(
                types.Part.from_bytes(
                    data=image_bytes,
                    mime_type="image/jpeg",
                )
            )
        except Exception as e:
            print(f"Error reading image {path}: {e}")

    parts.append(
        "These are 8 images taken while a small robot rotated in place."
        " Describe, in simple language, what is around the robot: "
        "things like walls, doors, open spaces, obstacles, people, or furniture."
        " Give a short summary of the surroundings."
    )

    try:
        print("Sending images to Gemini for analysis...")
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=parts,
        )
        description = response.text
        print("Gemini explore description:", description)
        speak_text(description)
    except Exception as e:
        print(f"Gemini explore error: {e}")
        speak_text("There was an error analyzing the images.")

    for path in image_paths:
        try:
            os.remove(path)
        except OSError:
            pass

    stop()


# ===== Text-to-Speech ===== #
def speak_text(text):
    try:
        tts = gTTS(text=text, lang='en')
        tts.save("response.mp3")

        mixer.music.load("response.mp3")
        mixer.music.play()

        while mixer.music.get_busy():
            time.sleep(0.1)

        os.remove("response.mp3")

    except Exception as e:
        print(f"TTS Error: {e}")


# ===== Command Matching Helpers ===== #
def matches(cmd: str, phrases):
    return any(p in cmd for p in phrases)


# ===== Main Assistant Loop ===== #
def run_assistant():
    check_connection_status()  # Display connection status
    print("Assistant is ready. Speak now...")

    with mic as source:
        r.adjust_for_ambient_noise(source)
        print("Listening...")

        try:
            audio = r.listen(source)
            command = r.recognize_google(audio)
            print(f"You said: {command}")

            cmd = command.lower().strip()

            if "exit" in cmd or "stop assistant" in cmd or "shutdown" in cmd:
                speak_text("Goodbye!")
                stop()
                return False

            if matches(cmd, ["explore", "explore mode", "scan area",
                             "scan surroundings", "what is around", "what's around"]):
                explore_mode()
                return True

            if matches(cmd, [
                "move forward", "go forward", "forward", "come forward",
                "go straight", "move straight", "drive forward"
            ]):
                speak_text("Moving forward.")
                forward()
                return True

            if matches(cmd, [
                "move back", "go back", "move backward", "go backward",
                "reverse", "back up", "go in reverse"
            ]):
                speak_text("Moving backward.")
                backward()
                return True

            if matches(cmd, [
                "move left", "go left", "turn left", "take left",
                "rotate left"
            ]):
                speak_text("Turning left.")
                left()
                return True

            if matches(cmd, [
                "move right", "go right", "turn right", "take right",
                "rotate right"
            ]):
                speak_text("Turning right.")
                right()
                return True

            if matches(cmd, ["stop car", "stop moving", "halt", "freeze"]):
                speak_text("Stopping the car.")
                stop()
                return True

            if client:
                print("Thinking with Gemini...")
                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=command
                )
                ai_reply = response.text
                print(f"Gemini replied: {ai_reply}")
                speak_text(ai_reply)
            else:
                speak_text("Gemini is not configured. Please set your API key.")

        except sr.UnknownValueError:
            speak_text("Sorry, I did not catch that.")
        except sr.RequestError:
            speak_text("Speech recognition error. Please check your internet connection.")
        except Exception as e:
            print(f"Unexpected error: {e}")
            speak_text("An internal error occurred.")

    return True


# ===== Main Entry ===== #
if __name__ == "__main__":
    try:
        if wifi_mode:
            speak_text(f"Hello, I am your Gemini assistant. ESP8266 connected via WiFi at {ESP8266_IP}. What can I help you with?")
        elif ser and ser.is_open:
            speak_text(f"Hello, I am your Gemini assistant. ESP8266 connected on {esp_port}. What can I help you with?")
        else:
            speak_text("Error: ESP8266 not connected. Please check connection.")
            raise SystemExit
        while run_assistant():
            time.sleep(1)
    finally:
        stop()
        if ser and ser.is_open:
            print("Closing USB connection...")
            ser.close()
            print("USB connection closed.")