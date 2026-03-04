# config.py
# การตั้งค่าการเชื่อมต่อ MariaDB ผ่าน SSH Tunnel
# host = 127.0.0.1 เพราะใช้ SSH Tunnel (port 3307 -> server port 3306)
#
# วิธีสร้าง SSH Tunnel:
#   ssh -L 3307:localhost:3306 ubuntu@192.168.16.66   (LAN)
#   ssh -L 3307:localhost:3306 ubuntu@202.29.4.66     (WAN)

DB_CONFIG = {
    "host":     "127.0.0.1",       # localhost เพราะมี SSH Tunnel
    "port":     3307,               # port ที่ตั้งใน SSH Tunnel (-L 3307:...)
    "user":     "dht22_XXXXXX",     # แทนที่ XXXXXX ด้วยรหัสนักศึกษา 7 หลักสุดท้าย
    "password": "Dht22@Nrru2026",
    "database": "dht22_XXXXXX",     # แทนที่ XXXXXX ด้วยรหัสนักศึกษา 7 หลักสุดท้าย
    "charset":  "utf8mb4",
}

SERIAL_BAUD = 9600
