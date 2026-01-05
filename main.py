import json
import re
from flask import Flask, request, jsonify
import easyocr
import cv2
import numpy as np
import time
import serial
import  requests
from sympy.codegen.ast import none

app = Flask(__name__)

reader = easyocr.Reader(['en'], gpu=False)

SERIAL_PORT_NANO = '/dev/ttyUSB0'
BAUD_RATE = 9600

ESP32_IP = '192.169.1.103'
CAPTURE_URL = f"http://{ESP32_IP}/capture"

print("System start....")
print(f"Nano Port: {SERIAL_PORT_NANO}")
print(f"Camera IP: {ESP32_IP}")
print("Waiting for Nano...")

def preprocess_image(img):


    if len(img.shape) == 3:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    else:
        gray = img

    noise_detect = cv2.bilateralFilter(gray, 9, 75, 75, cv2.BORDER_DEFAULT)


    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))

    clade_apply = clahe.apply(noise_detect)

    return clade_apply


def fix_common_ocr_errors(text):

    clean_text = text.replace(" ", "").replace(".", "").replace("-", "").upper()

    return clean_text.upper()

def is_valid_taiwan_plate(text):
    # Define regex patterns for Taiwan license plates

    "Check various Taiwan license plate formats"
    patterns = [
        r"^[A-Z]{2}[0-9]{4}$",  # Old plates & Electric (XX-1234)
        r"^[A-Z]{3}[0-9]{4}$",  # Popular plates (ABC-1234)
        r"^[0-9]{4}[A-Z]{2}$",  # Light Truck, Race Car, Motorcycle (1234-AB)
        r"^[A-Z]{2}[0-9]{3}$",  # Commercial Vehicle 3-digit (XX-123)
        r"^[A-Z]{3}[0-9]{3}$",  # Commercial Vehicle 3-digit (XXX-123)
        r"^[0-9]{3}[A-Z]{2}$",  # New Motorcycle 3-digit (123-AB)
    ]

    for pat in patterns:
        if re.match(pat, text):
            print(f"FOUND VALID TAIWAN PLATE: '{text}'")
            return True
    return False

@app.route('/detect', methods=['POST'])
def nano_detect_object():
    try:
        nano = serial.Serial(SERIAL_PORT_NANO, BAUD_RATE, timeout=1)
        time.sleep(2)
        print("Connect to Nano! Readt to detect objects")

        while True:
            if nano.in_waiting() > 0:
                try:

                    line = nano.readline().decode("utf-8").strip()
                except UnicodeDecodeError:
                    continue

                if line == "DETECTED":
                    print("Detected objects!, Requesting Snapshot")

                    try:

                        start_time = time.time()
                        response = requests.get(CAPTURE_URL, timeout=5)

                        if response.status_code == 200:
                            filename = f"visitor_{int(time.time())}.jpeg"
                            with open(filename, "wb") as f:
                                f.wrrite(response.content)
                            print(
                                f"[OK] saved {filename} ({len(response.content)} bytes) in {time.time() - start_time:.2f} seconds)")

                            npimg = np.frombuffer(response.content, np.uint8)
                            img = cv2.imdecode(npimg, cv2.IMREAD_COLOR)

                            processed_img = preprocess_image(img)
                            result = reader.readtext(processed_img, detail=0,
                                                     allowlist="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ")

                            finalPlate = none
                            max_len = 0

                            print("Raw OCR", result)
                            print(f"Raw OCR: {result}")

                            place_text = ""

                            for text in result:
                                clean_text = fix_common_ocr_errors(text)
                                print(f"Checking: '{clean_text}'")

                                if len(clean_text) < 4 or len(clean_text) > 8:
                                    continue
                                if clean_text.isalpha():
                                    print(f"Ignore Text(Only letters): '{clean_text}'")
                                    continue
                                if clean_text.isdigit():
                                    print(f"Ignore Number(Only digits): '{clean_text}'")
                                if is_valid_taiwan_plate(clean_text):
                                    print(f"FOUND VALID TAIWAN PLATE: '{clean_text}'")

                                    if len(clean_text) > max_len:
                                        max_len = len(clean_text)
                                        finalPlate = clean_text

                            if finalPlate:
                                print(f"Final plate: '{finalPlate}'")
                                result_json = json.dump({"status": "success", "plate": {finalPlate}})
                            else:
                                print({"status": "error", "message": "No Plate Deteced", "debug": result})
                    except Exception as e:
                        print(e)
    except KeyboardInterrupt:
        print("\n Exiting ...")
        if 'nano' in locals() and nano.is_open:
            nano.close()


#Import enabling GPU is Nvidia and setup correctly
#reader = easyocr.Reader(['en'], gpu = True)
#
# def detect_plate():
#     try:
#         # Load image from request
#         file = request.files['image']
#
#         # Convert image to opencv format
#         npimg = np.frombuffer((file.read()), np.uint8)
#         img = cv2.imdecode(npimg, cv2.IMREAD_COLOR)
#
#         #img preprocessing
#         processed_img = preprocess_image(img)
#
#
#
#         # Use easyOCR to detect text
#         result = reader.readtext(processed_img, detail=0, allowlist='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ')
#
#         finalPlate = None
#         max_len = 0
#
#         print("Raw OCR", result)
#         print(f"Raw OCR result: {result}")  # DEBUG: See what OCR found
#
#         place_text = ""
#         for text in result:
#             clean_text = fix_common_ocr_errors(text)
#             print(f"Checking: '{clean_text}'")  # DEBUG: See each cleaned text
#
#             if len(clean_text) < 4 or len(clean_text) > 8:
#                 continue
#
#             if clean_text.isalpha():
#                 print(f"Ignore Text(Only Letters): '{clean_text}'")
#                 continue
#
#             if clean_text.isdigit():
#                 print(f"Ignore Text(Only Digits): '{clean_text}'")
#                 continue
#
#             if is_valid_taiwan_plate(clean_text):
#                 print(f"FOUND VALID TAIWAN PLATE: '{clean_text}'")
#
#                 if len(clean_text) > max_len:
#                     max_len = len(clean_text)
#                     finalPlate = clean_text
#
#             # if len(clean_text) > 3 and re.search(pattern, clean_text):
#             #     if len(clean_text) > max_len:
#             #         max_len = len(clean_text)
#             #         finalPlate = clean_text
#
#             # for pat in pattern:
#             #     if re.match(pat, clean_text):
#             #         print(f"FOUND VALID TAIWAN PLATE: '{clean_text}'")
#             #         return jsonify({"status": "success", "plate": clean_text})
#
#         if finalPlate:
#             print(f"Final Plate: '{finalPlate}'")
#             return jsonify({"status": "success", "plate": finalPlate})
#         else:
#             return jsonify({"status": "error", "message": "No Plate Detected", "debug": result})
#
#     except Exception as e:
#         return jsonify({"status": "error", "message": str(e)})


if __name__ == '__main__':
    # Run server at 9091 port
    app.run(host='0.0.0.0', port=9091, debug=True)
