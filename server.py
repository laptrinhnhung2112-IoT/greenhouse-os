
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from pathlib import Path
from datetime import datetime
from threading import Lock
from werkzeug.utils import secure_filename
import os
import time

# =====================================================
# CONFIGURATION
# =====================================================

app = Flask(__name__)

# Giới hạn kích thước ảnh upload: 10 MB
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024


# Cấu hình CORS cho GitHub Pages và ESP32-CAM
CORS(
    app,
    resources={
        r"^/api/.*": {
            "origins": [
                "https://laptrinhnhung2112-iot.github.io"
            ]
        },
        r"^/latest\.jpg$": {
            "origins": [
                "https://laptrinhnhung2112-iot.github.io"
            ]
        },
        r"^/images/.*": {
            "origins": [
                "https://laptrinhnhung2112-iot.github.io"
            ]
        },
        r"^/upload$": {
            "origins": "*"
        }
    }
)


# Thư mục lưu ảnh trực tiếp trên laptop
SAVE_DIR = Path(
    r"D:\ESP32\Greenhouse\Camera"
)

# Chu kỳ lưu ảnh: 5 phút
SAVE_INTERVAL = 5 * 60

# Khóa tránh upload đồng thời
upload_lock = Lock()

# Thời điểm lưu ảnh gần nhất
last_saved_time = 0

# Tạo thư mục nếu chưa tồn tại
SAVE_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# =====================================================
# IMAGE MANAGEMENT
# =====================================================

def get_all_images():
    """
    Lấy danh sách ảnh trong ổ cứng laptop.
    Ảnh mới nhất đứng đầu.
    """

    images = []

    if not SAVE_DIR.exists():
        return images

    files = list(SAVE_DIR.glob("*.jpg"))

    files.sort(
        key=lambda file: file.stat().st_mtime,
        reverse=True
    )

    for file in files:

        timestamp = file.stat().st_mtime

        images.append({
    "filename": file.name,
    "url": f"/images/{file.name}",
    "time": datetime.fromtimestamp(
        timestamp
    ).isoformat(),
    "timestamp": timestamp
})

    return images


def get_latest_image():
    """
    Lấy ảnh mới nhất trên laptop.
    """

    images = get_all_images()

    if not images:
        return None

    return images[0]


# =====================================================
# INITIALIZE
# =====================================================

def initialize_last_saved_time():
    """
    Đọc ảnh cũ để tránh lưu liên tục
    sau khi khởi động lại Flask.
    """

    global last_saved_time

    images = get_all_images()

    if images:
        last_saved_time = images[0]["timestamp"]

    else:
        last_saved_time = 0


# =====================================================
# UPLOAD IMAGE FROM ESP32-CAM
# =====================================================

@app.route("/upload", methods=["POST"])
def upload_image():

    global last_saved_time

    with upload_lock:

        now = time.time()

        # ---------------------------------------------
        # CHECK SAVE INTERVAL
        # ---------------------------------------------

        remaining = SAVE_INTERVAL - (
            now - last_saved_time
        )

        if remaining > 0:

            return jsonify({
                "success": False,
                "message": "Chưa đến thời gian lưu ảnh tiếp theo.",
                "retry_after": int(remaining)
            }), 429

        # ---------------------------------------------
        # RECEIVE JPEG
        # ---------------------------------------------

        if "image" in request.files:

            image_data = request.files["image"].read()

        else:

            image_data = request.get_data()

        if not image_data:

            return jsonify({
                "success": False,
                "message": "Không nhận được dữ liệu ảnh."
            }), 400

        # Kiểm tra JPEG
        if not image_data.startswith(b"\xff\xd8"):

            return jsonify({
                "success": False,
                "message": "Dữ liệu gửi lên không phải JPEG."
            }), 400

        if not image_data.endswith(b"\xff\xd9"):

            return jsonify({
                "success": False,
                "message": "Ảnh JPEG chưa hoàn chỉnh."
            }), 400

        # ---------------------------------------------
        # CREATE FILENAME
        # ---------------------------------------------

        now_local = datetime.now()

        filename = (
            "camera_"
            + now_local.strftime("%Y%m%d_%H%M%S")
            + ".jpg"
        )

        local_path = SAVE_DIR / secure_filename(filename)

        # ---------------------------------------------
        # SAVE IMAGE TO LAPTOP
        # ---------------------------------------------

        temporary_path = local_path.with_suffix(".tmp")

        try:

            with open(temporary_path, "wb") as file:

                file.write(image_data)

            # Đổi tên sau khi ghi hoàn tất
            temporary_path.replace(local_path)

        except Exception:

            if temporary_path.exists():
                temporary_path.unlink()

            raise

        # Chỉ cập nhật thời gian sau khi lưu thành công
        last_saved_time = now

        print("====================================")
        print("CAMERA IMAGE SAVED")
        print("Filename:", filename)
        print("Path:", local_path)
        print("Size:", len(image_data), "bytes")
        print("====================================")

        return jsonify({
            "success": True,
            "message": "Lưu ảnh thành công trên laptop.",
            "filename": filename,
            "size": len(image_data),
            "saved_at": now_local.isoformat(),
            "next_save_after": SAVE_INTERVAL
        }), 200


# =====================================================
# CAMERA STATUS
# =====================================================

@app.route("/api/status", methods=["GET"])
def camera_status():

    latest = get_latest_image()

    if not latest:

        return jsonify({
            "success": True,
            "image_available": False,
            "last_updated": None,
            "message": "Chưa có ảnh camera."
        })

    return jsonify({
        "success": True,
        "image_available": True,
        "last_updated": latest["time"],
        "filename": latest["filename"],
        "total_images": len(get_all_images())
    })


# =====================================================
# CAMERA IMAGE HISTORY
# =====================================================

@app.route("/api/images", methods=["GET"])
def camera_history():

    images = get_all_images()

    return jsonify(images)


# =====================================================
# LATEST IMAGE
# =====================================================

@app.route("/latest.jpg", methods=["GET"])
def latest_image():

    latest = get_latest_image()

    if not latest:

        return jsonify({
            "success": False,
            "message": "Chưa có ảnh camera."
        }), 404

    response = send_from_directory(
        SAVE_DIR,
        latest["filename"],
        mimetype="image/jpeg",
        conditional=True
    )

    # Không cache ảnh mới nhất
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"

    return response


# =====================================================
# ACCESS IMAGE HISTORY
# =====================================================

@app.route("/images/<path:filename>", methods=["GET"])
def get_camera_image(filename):

    # Chỉ cho phép tên file JPEG
    if (
        Path(filename).name != filename
        or not filename.lower().endswith(".jpg")
    ):

        return jsonify({
            "success": False,
            "message": "Tên file không hợp lệ."
        }), 400

    response = send_from_directory(
        SAVE_DIR,
        filename,
        mimetype="image/jpeg",
        conditional=True
    )

    response.headers["Cache-Control"] = "public, max-age=3600"

    return response
# =====================================================
# HOME
# =====================================================

@app.route("/", methods=["GET"])
def home():

    return jsonify({
        "server": "VERDANT CAMERA SERVER",
        "status": "running",
        "storage": "LOCAL LAPTOP",
        "save_directory": str(SAVE_DIR),
        "upload_interval": "5 minutes",
        "firebase_storage": False,
        "github_image_sync": False
    })


# =====================================================
# ERROR HANDLING
# =====================================================

@app.errorhandler(413)
def file_too_large(error):

    return jsonify({
        "success": False,
        "message": "Ảnh vượt quá giới hạn 10 MB."
    }), 413


# =====================================================
# START SERVER
# =====================================================

if __name__ == "__main__":

    print("====================================")
    print(" VERDANT CAMERA SERVER STARTED")
    print("====================================")

    print("Local images:", SAVE_DIR)
    print("Image interval:", SAVE_INTERVAL, "seconds")

    print("Firebase Storage: DISABLED")
    print("GitHub image sync: DISABLED")

    initialize_last_saved_time()

    print("Last saved time:", last_saved_time)

    print("Flask address: http://0.0.0.0:5000")

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False,
        threaded=True
    )
