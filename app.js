import { firebaseConfig } from "./firebase-config.js";
// ==========================================
// CAMERA API - FLASK SERVER
// ==========================================
const CAMERA_API =
  "https://wellness-education-ferry-intervention.trycloudflare.com";

import { initializeApp } from "https://www.gstatic.com/firebasejs/11.10.0/firebase-app.js";
import {
  getAuth,
  createUserWithEmailAndPassword,
  signInWithEmailAndPassword,
  onAuthStateChanged,
  signOut,
} from "https://www.gstatic.com/firebasejs/11.10.0/firebase-auth.js";
import {
  getDatabase,
  ref,
  onValue,
  set,
  push,
  query,
  limitToLast,
} from "https://www.gstatic.com/firebasejs/11.10.0/firebase-database.js";
import {
  getStorage,
  ref as storageRef,
  getDownloadURL,
  listAll,
} from "https://www.gstatic.com/firebasejs/11.10.0/firebase-storage.js";

const app = initializeApp(firebaseConfig);
const auth = getAuth(app),
  db = getDatabase(app),
  storage = getStorage(app);
const $ = (id) => document.getElementById(id);
let creating = false,
  currentTelemetry = {},
  historyCache = [],
  chart;
const authView = $("authView"),
  appView = $("appView"),
  authForm = $("authForm");
function toast(msg) {
  const t = $("toast");
  t.textContent = msg;
  t.classList.add("show");
  setTimeout(() => t.classList.remove("show"), 2600);
}
function authMessage(msg) {
  $("authMessage").textContent = msg;
}
$("switchAuth").onclick = () => {
  creating = !creating;
  $("authTitle").textContent = creating
    ? "Tạo tài khoản mới."
    : "Chào mừng trở lại.";
  $("authHint").textContent = creating
    ? "Đăng ký để quản lý khu vườn của bạn."
    : "Đăng nhập để kết nối với khu vườn của bạn.";
  $("authSubmit").innerHTML = creating
    ? "Tạo tài khoản <span>↗</span>"
    : "Đăng nhập <span>↗</span>";
  $("switchText").textContent = creating
    ? "Đã có tài khoản?"
    : "Chưa có tài khoản?";
  $("switchAuth").textContent = creating ? "Đăng nhập" : "Tạo tài khoản";
  authMessage("");
};
authForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  authMessage("Đang xử lý...");
  try {
    const email = $("email").value.trim(),
      password = $("password").value;
    if (creating) await createUserWithEmailAndPassword(auth, email, password);
    else await signInWithEmailAndPassword(auth, email, password);
    authMessage("");
  } catch (err) {
    authMessage(friendlyError(err.code));
  }
});
function friendlyError(c) {
  return (
    {
      "auth/email-already-in-use": "Email đã được sử dụng.",
      "auth/invalid-email": "Email không hợp lệ.",
      "auth/weak-password": "Mật khẩu cần ít nhất 6 ký tự.",
      "auth/invalid-credential": "Email hoặc mật khẩu không đúng.",
      "auth/network-request-failed": "Không thể kết nối mạng.",
    }[c] || "Có lỗi: " + c
  );
}
$("logoutBtn").onclick = () => signOut(auth);
onAuthStateChanged(auth, (user) => {
  if (user) {
    authView.classList.add("hidden");
    appView.classList.remove("hidden");
    $("userEmail").textContent = user.email || "Member";
    startRealtime();
  } else {
    appView.classList.add("hidden");
    authView.classList.remove("hidden");
  }
});

async function refreshLatestCamera() {
  const img = $("latestCamera");
  const status = $("cameraStatus");
  const updated = $("cameraUpdated");

  if (!img || !status || !updated) return;

  status.textContent = "Đang tải ảnh...";

  const imageUrl = `${CAMERA_API}/latest.jpg?t=${Date.now()}`;

  const newImage = new Image();

  newImage.onload = async () => {
    img.src = imageUrl;

    status.textContent = "Đã kết nối - Có ảnh mới";

    try {
      const response = await fetch(`${CAMERA_API}/api/status`, {
        cache: "no-store",
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const data = await response.json();

      updated.textContent = data.last_updated
        ? new Date(data.last_updated).toLocaleString("vi-VN")
        : "Chưa có thời gian cập nhật";
    } catch (error) {
      console.error("Camera status error:", error);
      updated.textContent = "Không lấy được thời gian";
    }
  };

  newImage.onerror = () => {
    status.textContent = "Không tải được ảnh từ máy tính";
    console.error("Camera image error:", imageUrl);
  };

  newImage.src = imageUrl;
}

// Tự động cập nhật ảnh mỗi 10 giây
setInterval(() => {
  if ($("camera").classList.contains("active")) {
    refreshLatestCamera();
  }
}, 10000);

// Nút cập nhật ảnh thủ công
$("refreshCamera").addEventListener("click", () => {
  refreshLatestCamera();
});

// Tự động kiểm tra ảnh mới mỗi 10 giây
setInterval(() => {
  if ($("camera").classList.contains("active")) {
    refreshLatestCamera();
  }
}, 10000);
function startRealtime() {
  const base = "greenhouse";
  onValue(
    ref(db, `${base}/telemetry/latest`),
    (snap) => {
      const d = snap.val();
      if (!d) return;
      currentTelemetry = d;
      renderTelemetry(d);
      $("connectionText").textContent = "Đang đồng bộ";
      $("lastUpdated").textContent =
        "Cập nhật " + new Date(d.ts || Date.now()).toLocaleTimeString("vi-VN");
    },
    (err) => {
      $("connectionText").textContent = "Mất kết nối";
      toast("Không đọc được dữ liệu: " + err.message);
    },
  );
  onValue(ref(db, `${base}/actuatorState`), (snap) =>
    renderActuators(snap.val() || {}),
  );
  onValue(
    query(ref(db, `${base}/telemetry/history`), limitToLast(30)),
    (snap) => {
      const val = snap.val() || {};
      historyCache = Object.values(val).sort(
        (a, b) => (a.ts || 0) - (b.ts || 0),
      );
      renderHistory();
      renderChart();
    },
  );
  $("todayLabel").textContent = new Date().toLocaleDateString("vi-VN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}
function renderTelemetry(d) {
  $("temperature").textContent = fmt(d.temperature, 1);
  $("humidity").textContent = fmt(d.humidity, 0);
  $("soil").textContent = fmt(d.soilPercent, 0);
  $("light").textContent = fmt(d.lightRaw, 0);
  $("soilBar").style.width =
    Math.max(0, Math.min(100, Number(d.soilPercent) || 0)) + "%";
  $("espState").textContent = "ONLINE";
  $("stmState").textContent = d.lightRaw == null ? "--" : "DATA OK";
  $("esp8266State").textContent = "LINKED";
}
function fmt(v, n) {
  return Number.isFinite(Number(v)) ? Number(v).toFixed(n) : "--";
}
function renderActuators(d) {
  ["pump", "fan", "light"].forEach((k) => {
    const el = document.querySelector(`[data-command="${k}"]`);
    if (el) el.checked = !!d[k];
    $(k + "State").textContent = d[k] ? "ON" : "OFF";
  });
  const angle = Number(d.servo ?? 90);
  $("servoSlider").value = angle;
  $("servoValue").textContent = angle;
}
async function sendCommand(patch) {
  try {
    const user = auth.currentUser;
    if (!user) throw Error("Chưa đăng nhập");
    await set(ref(db, "greenhouse/commands"), {
      ...patch,
      updatedAt: Date.now(),
      updatedBy: user.uid,
    });
    toast("Đã gửi lệnh đến nhà kính");
  } catch (e) {
    toast("Gửi lệnh thất bại: " + e.message);
  }
}
document
  .querySelectorAll("[data-command]")
  .forEach((el) =>
    el.addEventListener("change", () =>
      sendCommand({ [el.dataset.command]: el.checked }),
    ),
  );
$("servoSlider").addEventListener(
  "input",
  (e) => ($("servoValue").textContent = e.target.value),
);
$("servoSlider").addEventListener("change", (e) =>
  sendCommand({ servo: Number(e.target.value) }),
);
function renderHistory() {
  const rows = historyCache
    .slice()
    .reverse()
    .map(
      (d) =>
        `<tr><td>${new Date(d.ts || Date.now()).toLocaleString("vi-VN")}</td><td>${fmt(d.temperature, 1)} °C</td><td>${fmt(d.humidity, 0)} %</td><td>${fmt(d.soilPercent, 0)} %</td><td>${fmt(d.lightRaw, 0)}</td></tr>`,
    )
    .join("");
  $("historyRows").innerHTML =
    rows || '<tr><td colspan="5">Chưa có dữ liệu.</td></tr>';
}
function renderChart() {
  const labels = historyCache.map((d) =>
    new Date(d.ts || Date.now()).toLocaleTimeString("vi-VN", {
      hour: "2-digit",
      minute: "2-digit",
    }),
  );
  if (chart) chart.destroy();
  chart = new Chart($("trendChart"), {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label: "Nhiệt độ °C",
          data: historyCache.map((d) => d.temperature),
          borderColor: "#347d5b",
          backgroundColor: "#347d5b18",
          fill: true,
          tension: 0.35,
          pointRadius: 0,
        },
        {
          label: "Độ ẩm đất %",
          data: historyCache.map((d) => d.soilPercent),
          borderColor: "#c0d66b",
          tension: 0.35,
          pointRadius: 0,
        },
      ],
    },
    options: {
      responsive: true,
      plugins: {
        legend: {
          labels: { usePointStyle: true, boxWidth: 7, font: { size: 10 } },
        },
      },
      scales: {
        x: {
          ticks: { maxTicksLimit: 6, font: { size: 9 } },
          grid: { display: false },
        },
        y: { ticks: { font: { size: 9 } }, grid: { color: "#edf0ea" } },
      },
    },
  });
}

async function loadCameraHistory() {
  const grid = $("cameraGrid");

  if (!grid) {
    console.error("Không tìm thấy cameraGrid trong HTML");
    return;
  }

  grid.innerHTML = `
        <div class="camera-empty">
            <p>Đang tải lịch sử hình ảnh...</p>
        </div>
    `;

  try {
    const response = await fetch(`${CAMERA_API}/api/images`, {
      cache: "no-store",
    });

    if (!response.ok) {
      throw new Error(`Flask trả về lỗi HTTP ${response.status}`);
    }

    const images = await response.json();

    if (!Array.isArray(images) || images.length === 0) {
      grid.innerHTML = `
                <div class="camera-empty">
                    <p>Chưa có ảnh nào trong thư mục Camera.</p>
                </div>
            `;
      return;
    }

    grid.innerHTML = images
      .map((image) => {
        const url = `${CAMERA_API}${image.url}?t=${Date.now()}`;
        return `
                <article class="camera-card">
                    <img
                        loading="lazy"
                        src="${url}"
                        alt="Greenhouse camera"
                        onerror="this.alt='Không tải được ảnh';"
                    >

                    <div>
                        ${new Date(image.time).toLocaleString("vi-VN")}
                    </div>

                    <div>${image.filename}</div>
                </article>
            `;
      })
      .join("");
  } catch (error) {
    console.error("Camera history error:", error);

    grid.innerHTML = `
            <div class="camera-empty">
                <p>Không tải được lịch sử ảnh.</p>
                <p>${error.message}</p>
            </div>
        `;
  }
}

const historyButton = $("refreshCameraHistory");

if (historyButton) {
  historyButton.addEventListener("click", () => {
    loadCameraHistory();
  });
}

document.querySelectorAll(".nav-item[data-target]").forEach((btn) =>
  btn.addEventListener("click", () => {
    document
      .querySelectorAll(".nav-item")
      .forEach((x) => x.classList.remove("active"));
    btn.classList.add("active");
    document
      .querySelectorAll(".page")
      .forEach((x) => x.classList.remove("active"));
    $(btn.dataset.target).classList.add("active");
    $("pageTitle").textContent = {
      overview: "Tổng quan",
      controls: "Điều khiển",
      history: "Lịch sử dữ liệu",
      camera: "Camera",
    }[btn.dataset.target];
    if (btn.dataset.target === "camera") {
      refreshLatestCamera();
      loadCameraHistory();
    }
  }),
);
