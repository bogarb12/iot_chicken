-- ==========================================================
-- DHT22 IoT Chicken — MariaDB Setup Script
-- CED NRRU Server (ced.nrru.ac.th)
-- ==========================================================
-- วิธีใช้:
--   1. SSH เข้า CED Server: ssh ubuntu@192.168.16.66 (LAN) หรือ ssh ubuntu@202.29.4.66 (WAN)
--   2. เข้า MariaDB: sudo mysql
--   3. แทนที่ XXXXXX ด้วยรหัสนักศึกษา 7 หลักสุดท้าย แล้วรันคำสั่งด้านล่าง
--
-- ตัวอย่าง: รหัส 6601234 -> XXXXXX = 6601234
--
-- ⚠️ ห้าม DROP DATABASE ที่ไม่ใช่ของตนเอง (huathale, tpmap_help เป็นระบบ Production)
-- ==========================================================

-- 1. สร้างฐานข้อมูล
CREATE DATABASE IF NOT EXISTS dht22_XXXXXX
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 2. สร้าง User สำหรับ Flask (ไม่ใช้ root)
CREATE USER IF NOT EXISTS 'dht22_XXXXXX'@'localhost' IDENTIFIED BY 'Dht22@Nrru2026';
GRANT ALL PRIVILEGES ON dht22_XXXXXX.* TO 'dht22_XXXXXX'@'localhost';
FLUSH PRIVILEGES;

-- 3. สร้างตารางเก็บข้อมูลเซ็นเซอร์
USE dht22_XXXXXX;

CREATE TABLE IF NOT EXISTS sensor_readings (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  temperature DECIMAL(5,1) NOT NULL COMMENT 'อุณหภูมิ (°C)',
  humidity    DECIMAL(5,1) NOT NULL COMMENT 'ความชื้นสัมพัทธ์ (%RH)',
  heat_index  DECIMAL(5,1) NULL     COMMENT 'Heat Index (°C)',
  recorded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_recorded_at (recorded_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 4. ตรวจสอบว่าตารางสร้างสำเร็จ
DESCRIBE sensor_readings;

-- ==========================================================
-- Query ตัวอย่างสำหรับตรวจสอบข้อมูล
-- ==========================================================

-- ดู 10 รายการล่าสุด
-- SELECT * FROM sensor_readings ORDER BY id DESC LIMIT 10;

-- นับจำนวนข้อมูลทั้งหมด
-- SELECT COUNT(*) AS total FROM sensor_readings;

-- ค่าเฉลี่ยวันนี้
-- SELECT
--   ROUND(AVG(temperature), 1) AS avg_temp,
--   ROUND(AVG(humidity), 1)    AS avg_hum,
--   COUNT(*)                   AS readings
-- FROM sensor_readings
-- WHERE DATE(recorded_at) = CURDATE();

-- ค่าเฉลี่ยรายชั่วโมงวันนี้
-- SELECT HOUR(recorded_at) AS hour,
--   ROUND(AVG(temperature), 1) AS avg_temp,
--   ROUND(AVG(humidity), 1)    AS avg_hum,
--   COUNT(*) AS readings
-- FROM sensor_readings
-- WHERE DATE(recorded_at) = CURDATE()
-- GROUP BY HOUR(recorded_at)
-- ORDER BY hour;
