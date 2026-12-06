# Hợp đồng dữ liệu Firebase cho firmware

Database root: `greenhouse`

## Firmware ghi lên cloud
`greenhouse/telemetry` (số và boolean; `updatedAt` là Unix milliseconds):
```json
{
  "soil_pct": 42,
  "temperature": 29.4,
  "humidity": 71,
  "light_pct": 58,
  "light_adc": 2300,
  "stm32_online": true,
  "esp8266_online": true,
  "camera_online": false,
  "updatedAt": 1796550000000
}
```
`greenhouse/status`:
```json
{ "auto": true, "pump": false, "fan": true, "lamp": false, "servo": 90 }
```

## Web ghi lệnh
`greenhouse/commands`:
```json
{
  "pump": true,
  "fan": false,
  "lamp": true,
  "servo": 90,
  "auto": false,
  "issuedAt": 1796550000000,
  "issuedBy": "firebase-auth-uid"
}
```
Các trường trong `commands` là tùy chọn; chỉ xử lý trường có mặt. Firmware nên lưu `lastProcessedIssuedAt`/command ID để không thực thi lại cùng lệnh sau khi reconnect. Sau khi áp dụng, firmware cập nhật `status` với trạng thái thực tế.

## Firmware đọc cấu hình
`greenhouse/config`:
```json
{ "dry_threshold": 35, "stop_threshold": 55, "updatedAt": 1796550000000 }
```

## Nguyên tắc an toàn
- Kiểm tra kiểu dữ liệu và giới hạn servo 0–180, ngưỡng 0–100.
- Không bật bơm vô thời hạn; có timeout cứng và điều kiện dừng an toàn.
- Mất cloud: giữ chế độ an toàn tại chỗ; logic tự động quan trọng nên chạy local trên MCU, không phụ thuộc kết nối Internet.
- Dùng xác thực thiết bị và quyền ghi tối thiểu. Không dùng database secret/service-account key trong firmware.
- Rules mẫu chỉ cho người dùng đã đăng nhập đọc mọi dữ liệu và ghi commands/config. Firmware cần cơ chế xác thực riêng có quyền ghi telemetry/status.
