# DHT22 IoT Chicken Dashboard

ระบบอ่านค่าเซ็นเซอร์ DHT22 จาก Arduino แล้วบันทึกลง MariaDB บน CED NRRU Server ผ่าน SSH Tunnel พร้อม Dashboard แสดงผล Real-time

## ขั้นตอนการตั้งค่า

### 1. ตั้งค่า MariaDB บน CED Server

SSH เข้า Server แล้วรัน SQL setup script:

```bash
# เชื่อมต่อ LAN
ssh ubuntu@192.168.16.66

# เชื่อมต่อ WAN
ssh ubuntu@202.29.4.66

# เข้า MariaDB แล้วรัน setup_database.sql
sudo mysql
```

แก้ไขไฟล์ `setup_database.sql` โดยแทนที่ `XXXXXX` ด้วยรหัสนักศึกษา 7 หลักสุดท้าย แล้วรันคำสั่ง SQL ทีละบรรทัด

### 2. แก้ไข config.py

แทนที่ `XXXXXX` ด้วยรหัสนักศึกษาของตนเอง:

```python
"user":     "dht22_6601234",
"database": "dht22_6601234",
```

### 3. ติดตั้ง Python Dependencies

```bash
pip install -r requirements.txt
```

### 4. สร้าง SSH Tunnel (เปิด Terminal ใหม่ ค้างไว้ตลอด)

```bash
# LAN
ssh -L 3307:localhost:3306 ubuntu@192.168.16.66

# WAN
ssh -L 3307:localhost:3306 ubuntu@202.29.4.66
```

### 5. รัน Flask Server

```bash
python app.py
# หรือระบุ port
python app.py --port COM7
python app.py --port /dev/ttyUSB0
```

### 6. เปิด Dashboard

เปิดเบราว์เซอร์ที่ http://localhost:5000

## API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/` | GET | Dashboard หน้าเว็บ |
| `/api/sensor` | GET | ค่าล่าสุดจาก memory |
| `/api/history/db` | GET | 100 รายการล่าสุดจาก MariaDB |
| `/api/stats` | GET | สถิติวันนี้ (AVG, MIN, MAX) |

## โครงสร้างตาราง sensor_readings

| Column | Type | Description |
|---|---|---|
| `id` | BIGINT AUTO_INCREMENT | Primary Key |
| `temperature` | DECIMAL(5,1) | อุณหภูมิ (°C) |
| `humidity` | DECIMAL(5,1) | ความชื้นสัมพัทธ์ (%RH) |
| `heat_index` | DECIMAL(5,1) NULL | Heat Index (°C) |
| `recorded_at` | DATETIME | เวลาที่บันทึก |
