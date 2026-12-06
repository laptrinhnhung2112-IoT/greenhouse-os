# Greenhouse OS – Firebase + GitHub Pages

## 1. Thư mục
- `index.html`: giao diện Greenhouse OS đã chuyển từ `/api/state` và `/api/control` sang Firebase Realtime Database.
- `database.rules.json`: Security Rules mẫu. Người dùng đăng nhập được đọc dữ liệu và gửi lệnh; chỉ thiết bị/backend có quyền phù hợp mới được ghi telemetry/status.
- `hardware-data-contract.md`: cấu trúc dữ liệu để firmware tích hợp.

## 2. Tạo Firebase
1. Mở https://console.firebase.google.com/ → Add project → tạo dự án.
2. Trong Project settings → General → Your apps → Add app → Web (`</>`). Đặt tên app và đăng ký.
3. Sao chép `firebaseConfig` Firebase cung cấp.
4. Vào Build → Authentication → Get started → Sign-in method → bật Email/Password.
5. Vào Authentication → Users → Add user. Tạo email/mật khẩu cho từng người được phép dùng web. Không bật đăng ký công khai trong giao diện.
6. Vào Build → Realtime Database → Create database. Chọn vị trí gần người dùng/thiết bị (ví dụ Singapore nếu được cung cấp), tạo database.
7. Sao chép URL database. Dạng URL tùy vùng: `https://<database-name>.<region>.firebasedatabase.app`.
8. Trong `index.html`, thay `YOUR_API_KEY`, `YOUR_PROJECT_ID`, `YOUR_DATABASE_NAME.REGION.firebasedatabase.app`, `YOUR_APP_ID` bằng cấu hình thật. `authDomain` và `projectId` cũng thay theo dự án.
9. Trong Realtime Database → Rules, dán nội dung `database.rules.json` và Publish.

**Không dùng Test mode hoặc Rules cho phép `.read: true` / `.write: true` khi vận hành thật.** API key cấu hình web không phải mật khẩu quản trị; tuyệt đối không đưa service-account private key, database secret hay token quản trị vào GitHub.

## 3. Cấu trúc dữ liệu RTDB
```json
{
  "greenhouse": {
    "telemetry": {
      "soil_pct": 42,
      "temperature": 29.4,
      "humidity": 71,
      "light_pct": 58,
      "light_adc": 2300,
      "stm32_online": true,
      "esp8266_online": true,
      "camera_online": false,
      "updatedAt": 1796550000000
    },
    "status": {
      "auto": true,
      "pump": false,
      "fan": true,
      "lamp": false,
      "servo": 90
    },
    "commands": {
      "pump": true,
      "issuedAt": 1796550000000,
      "issuedBy": "firebase-auth-uid"
    },
    "config": {
      "dry_threshold": 35,
      "stop_threshold": 55
    }
  }
}
```
Web lắng nghe `telemetry`, `status`, `config` theo thời gian thực. Khi người dùng thao tác, web ghi lệnh vào `greenhouse/commands`. Firmware phải đọc lệnh này, kiểm tra hợp lệ, thực thi và cập nhật `greenhouse/status`.

## 4. Đưa lên GitHub Pages
1. Đăng nhập https://github.com → dấu `+` → New repository.
2. Đặt tên ví dụ `greenhouse-os`, chọn Public nếu muốn mọi người truy cập trang; Create repository.
3. Chọn Add file → Upload files, tải `index.html` lên thư mục gốc (có thể tải cả `database.rules.json` và tài liệu).
4. Commit changes.
5. Vào Settings → Pages → Build and deployment → Deploy from a branch.
6. Chọn Branch `main`, Folder `/(root)` → Save.
7. Chờ GitHub triển khai. URL thường có dạng `https://TEN-GITHUB.github.io/greenhouse-os/`.
8. Mở URL bằng điện thoại dùng 4G/5G. Đăng nhập bằng tài khoản Firebase đã tạo. Nếu sửa `index.html`, commit lại để GitHub Pages cập nhật.

GitHub Pages chỉ phục vụ website tĩnh; nó không chạy `/api/control` hoặc server Python/Node. Phiên bản này dùng Firebase trực tiếp nên không cần API server trên GitHub Pages.

## 5. Kết nối phần cứng – bắt buộc phải làm
Code HTML gốc chỉ gọi `/api/state` và `/api/control`; file bạn gửi không có firmware STM32/ESP8266/ESP32. Vì vậy phần web đã được chuyển sang Firebase, nhưng không thể khẳng định phần cứng sẽ chạy cho đến khi firmware được sửa theo `hardware-data-contract.md`.

Thiết kế khuyến nghị:
- STM32 tiếp tục đọc cảm biến và giao tiếp UART với ESP8266/ESP32 gateway.
- Gateway có Wi-Fi Internet, đăng nhập Firebase bằng danh tính thiết bị có quyền tối thiểu.
- Gateway định kỳ đẩy cảm biến/trạng thái lên `greenhouse/telemetry` và `greenhouse/status`.
- Gateway lắng nghe `greenhouse/commands` và `greenhouse/config`, kiểm tra lệnh mới rồi gửi lệnh UART/GPIO đến bo mạch phụ trách.
- Không để trình duyệt ghi trực tiếp vào `telemetry`/`status`; chỉ firmware mới được ghi các nhánh này.

Với Rules mẫu trong repo, firmware chưa được cấp quyền ghi. Bạn cần triển khai xác thực thiết bị an toàn, ví dụ backend cấp Firebase custom token cho từng thiết bị, hoặc một tài khoản thiết bị có quyền giới hạn. Không nhúng service-account key/database secret vào firmware hay website. Có thể dùng Cloud Functions/Cloud Run làm lớp trung gian cấp token và xác thực lệnh.

## 6. Camera xem từ xa
URL `http://192.168.x.x/...` chỉ chạy trong mạng Wi-Fi nhà kính, người ở xa không truy cập được. Có ba hướng:
1. Dùng VPN như Tailscale/WireGuard để người xem vào mạng nhà kính (phù hợp cá nhân).
2. Dùng Cloudflare Tunnel/HTTPS gateway có xác thực để công bố luồng camera; không mở port camera trần ra Internet.
3. Gửi ảnh chụp định kỳ từ ESP32-CAM lên Firebase Storage, web hiển thị ảnh mới nhất. Realtime Database không phù hợp để truyền video liên tục.

Không đưa camera công khai nếu không có xác thực. Đảm bảo luồng camera hỗ trợ HTTPS và trình duyệt có thể tải ảnh/stream.

## 7. Kiểm tra trước khi vận hành
- Đăng nhập được từ mạng 4G.
- Tài khoản không đăng nhập không đọc/ghi được dữ liệu.
- Người dùng có thể ghi `commands`, nhưng không thể sửa `telemetry` và `status`.
- Rút Wi-Fi gateway thì giao diện phải báo dữ liệu cũ/mất kết nối (cần firmware cập nhật heartbeat).
- Có nút dừng khẩn cấp vật lý tại nhà kính. Không phụ thuộc hoàn toàn vào Internet/Firebase để dừng máy bơm.
- Firmware cần giới hạn thời gian chạy bơm, xử lý mất mạng, watchdog, trạng thái an toàn và xác nhận lệnh.
