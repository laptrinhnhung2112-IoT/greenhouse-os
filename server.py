
from flask import Flask, request, send_from_directory, jsonify, abort
from flask_cors import CORS
from datetime import datetime
from pathlib import Path
import threading

app = Flask(__name__)

# Cho phép GitHub Pages truy cập API camera
CORS(app, resources={
    r"/api/*": {
        "origins": ["https://laptrinhnhung2112-iot.github.io"]
    },
    r"/latest.jpg": {
        "origins": ["https://laptrinhnhung2112-iot.github.io"]
    },
    r"/camera-images/*": {
        "origins": ["https://laptrinhnhung2112-iot.github.io"]
    }
})

# Thư mục lưu ảnh trên máy tính
SAVE_DIR = Path(r"D:\ESP32\Greenhouse\Camera")
SAVE_DIR.mkdir(parents=True, exist_ok=True)
# Thư mục chứa giao diện website
WEB_DIR = Path(r"D:\ESP32\smart-greenhouse-iot-starter\smart-greenhouse-iot\web")

# Kiểm tra thư mục website
WEB_DIR.mkdir(parents=True, exist_ok=True)

LATEST_IMAGE = SAVE_DIR / "latest.jpg"

lock = threading.Lock()
latest_time = None


# 1. ESP32-CAM gửi ảnh lên server - KHÔNG TOKEN
@app.route("/upload", methods=["POST"])
def upload_image():
    global latest_time

    image_data = request.get_data()

    if not image_data:
        return jsonify({"error": "Không nhận được dữ liệu ảnh"}), 400

    if not image_data.startswith(b"\xff\xd8"):
        return jsonify({"error": "Ảnh không đúng định dạng JPEG"}), 400

    now = datetime.now()

    filename = now.strftime("greenhouse_%Y%m%d_%H%M%S_%f.jpg")
    image_path = SAVE_DIR / filename

    try:
        with lock:
            image_path.write_bytes(image_data)
            LATEST_IMAGE.write_bytes(image_data)
            latest_time = now.isoformat(timespec="seconds")

        print(f"[SUCCESS] Saved: {filename}")

        return jsonify({
            "status": "success",
            "filename": filename,
            "time": latest_time
        }), 200

    except Exception as e:
        print("[ERROR]", e)
        return jsonify({"error": str(e)}), 500


# 2. API lấy lịch sử ảnh
@app.route("/api/images", methods=["GET"])
def get_camera_images():

    extensions = {".jpg", ".jpeg", ".png", ".webp"}

    images = [
        f for f in SAVE_DIR.iterdir()
        if f.is_file()
        and f.suffix.lower() in extensions
        and f.name.lower() != "latest.jpg"
    ]

    images.sort(
        key=lambda f: f.stat().st_mtime,
        reverse=True
    )

    result = []

    for file in images:
        result.append({
            "filename": file.name,
            "url": f"/camera-images/{file.name}",
            "time": datetime.fromtimestamp(
                file.stat().st_mtime
            ).isoformat(timespec="seconds")
        })

    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response


# 3. Lấy ảnh lịch sử
@app.route("/camera-images/<path:filename>")
def get_camera_image(filename):

    response = send_from_directory(
        str(SAVE_DIR),
        filename
    )

    response.headers["Cache-Control"] = "no-store"
    return response


# 4. Lấy ảnh mới nhất
@app.route("/latest.jpg")
def latest_camera():

    if not LATEST_IMAGE.exists():
        abort(404, description="Chưa có ảnh camera")

    response = send_from_directory(
        str(SAVE_DIR),
        "latest.jpg",
        mimetype="image/jpeg"
    )

    response.headers["Cache-Control"] = (
        "no-store, no-cache, must-revalidate, max-age=0"
    )

    return response


# 5. Kiểm tra trạng thái camera
@app.route("/api/status")
def status():

    last_updated = latest_time

    if last_updated is None and LATEST_IMAGE.exists():
        last_updated = datetime.fromtimestamp(
            LATEST_IMAGE.stat().st_mtime
        ).isoformat(timespec="seconds")

    return jsonify({
        "image_available": LATEST_IMAGE.exists(),
        "last_updated": last_updated
    })

# 6. Trang chủ website
@app.route("/")
def home():
    return send_from_directory(
        str(WEB_DIR),
        "index.html"
    )


# 7. Phục vụ CSS, JS và Firebase config
@app.route("/<path:filename>")
def frontend_files(filename):

    allowed_files = {
        "style.css",
        "app.js",
        "firebase-config.js"
    }

    if filename not in allowed_files:
        abort(404)

    return send_from_directory(
        str(WEB_DIR),
        filename
    )


if __name__ == "__main__":

    print("================================")
    print(" VERDANT CAMERA SERVER STARTED")
    print("================================")
    print("Image folder:", SAVE_DIR)
    print("Latest image:", LATEST_IMAGE)

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False,
        threaded=True
    )
