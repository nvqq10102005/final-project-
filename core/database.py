import sqlite3
import json
from datetime import datetime
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

class LoginDatabase:
    """
    Quản lý SQLite database để lưu lịch sử đăng nhập
    - Dùng để phân tích rủi ro
    - Cải thiện model trong tương lai
    """
    
    def __init__(self, db_path: str = 'data/login_history.db'):
        self.db_path = db_path
        self._ensure_db_exists()
    
    def _ensure_db_exists(self):
        """Tạo database và bảng nếu chưa tồn tại"""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Bảng lưu lịch sử đăng nhập
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS login_history (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT NOT NULL,
                        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                        hour INTEGER,
                        known_device INTEGER,
                        known_ip INTEGER,
                        failed_attempts INTEGER,
                        risk_score REAL,
                        mfa_required INTEGER,
                        mfa_verified INTEGER,
                        ip_address TEXT,
                        device_id TEXT,
                        status TEXT,
                        user_agent TEXT
                    )
                ''')
                
                # Bảng lưu device/IP đã biết
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS user_devices (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT NOT NULL,
                        device_id TEXT,
                        ip_address TEXT,
                        first_seen DATETIME DEFAULT CURRENT_TIMESTAMP,
                        last_seen DATETIME DEFAULT CURRENT_TIMESTAMP,
                        is_trusted INTEGER DEFAULT 0,
                        UNIQUE(username, device_id, ip_address)
                    )
                ''')
                
                conn.commit()
                logger.info(f"✓ Database initialized at {self.db_path}")

                # Ensure users table exists for credentials and MFA secrets
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS users (
                        username TEXT PRIMARY KEY,
                        password_hash TEXT,
                        mfa_secret TEXT,
                        mfa_enabled INTEGER DEFAULT 0,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                ''')
                conn.commit()
        
        except Exception as e:
            logger.error(f"Error initializing database: {e}")
            raise
    
    def record_login(self, login_data: dict) -> int:
        """
        Ghi nhận lần đăng nhập
        
        Args:
            login_data: {
                'username': str,
                'hour': int,
                'known_device': bool,
                'known_ip': bool,
                'failed_attempts': int,
                'risk_score': float,
                'mfa_required': bool,
                'mfa_verified': bool,
                'ip_address': str,
                'device_id': str,
                'status': str ('success', 'failed', 'mfa_required'),
                'user_agent': str
            }
        
        Returns:
            Login record ID
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO login_history (
                        username, hour, known_device, known_ip, failed_attempts,
                        risk_score, mfa_required, mfa_verified, ip_address,
                        device_id, status, user_agent
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    login_data.get('username'),
                    login_data.get('hour'),
                    int(login_data.get('known_device', 0)),
                    int(login_data.get('known_ip', 0)),
                    login_data.get('failed_attempts', 0),
                    login_data.get('risk_score', 0),
                    int(login_data.get('mfa_required', 0)),
                    int(login_data.get('mfa_verified', 0)),
                    login_data.get('ip_address'),
                    login_data.get('device_id'),
                    login_data.get('status'),
                    login_data.get('user_agent')
                ))
                conn.commit()
                record_id = cursor.lastrowid
                logger.info(f"✓ Login recorded - User: {login_data.get('username')}, ID: {record_id}")
                return record_id
        
        except Exception as e:
            logger.error(f"Error recording login: {e}")
            return -1
    
    def record_device(self, username: str, device_id: str, ip_address: str):
        """Ghi nhận device/IP đã được xác thực"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO user_devices 
                    (username, device_id, ip_address, last_seen)
                    VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                ''', (username, device_id, ip_address))
                conn.commit()
                logger.info(f"✓ Device recorded - User: {username}, Device: {device_id}")
        
        except Exception as e:
            logger.error(f"Error recording device: {e}")

    def set_device_trusted(self, username: str, device_id: str, ip_address: str, is_trusted: int = 1):
        """Mark a device as trusted (after MFA confirmed)"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO user_devices (username, device_id, ip_address, last_seen, is_trusted)
                    VALUES (?, ?, ?, CURRENT_TIMESTAMP, ?)
                ''', (username, device_id, ip_address, int(is_trusted)))
                conn.commit()
                logger.info(f"✓ Device trusted - User: {username}, Device: {device_id}")
        except Exception as e:
            logger.error(f"Error setting device trusted: {e}")

    def create_user(self, username: str, password_hash: str) -> bool:
        """Create a new user with hashed password"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO users (username, password_hash) VALUES (?, ?)
                ''', (username, password_hash))
                conn.commit()
                logger.info(f"✓ User created: {username}")
                return True
        except sqlite3.IntegrityError:
            logger.warning(f"User already exists: {username}")
            return False
        except Exception as e:
            logger.error(f"Error creating user: {e}")
            return False

    def get_user(self, username: str) -> dict | None:
        """Return user row as dict or None"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''SELECT username, password_hash, mfa_secret, mfa_enabled FROM users WHERE username=?''', (username,))
                row = cursor.fetchone()
                if not row:
                    return None
                return {
                    'username': row[0],
                    'password_hash': row[1],
                    'mfa_secret': row[2],
                    'mfa_enabled': bool(row[3])
                }
        except Exception as e:
            logger.error(f"Error getting user: {e}")
            return None

    def update_password(self, username: str, new_password_hash: str) -> bool:
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''UPDATE users SET password_hash=? WHERE username=?''', (new_password_hash, username))
                conn.commit()
                logger.info(f"✓ Password updated for {username}")
                return True
        except Exception as e:
            logger.error(f"Error updating password: {e}")
            return False

    def set_user_secret(self, username: str, secret: str) -> bool:
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''UPDATE users SET mfa_secret=?, mfa_enabled=1 WHERE username=?''', (secret, username))
                conn.commit()
                logger.info(f"✓ MFA secret set for {username}")
                return True
        except Exception as e:
            logger.error(f"Error setting user secret: {e}")
            return False

    def get_user_secret(self, username: str) -> str | None:
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''SELECT mfa_secret FROM users WHERE username=?''', (username,))
                row = cursor.fetchone()
                return row[0] if row else None
        except Exception as e:
            logger.error(f"Error getting user secret: {e}")
            return None
    
    def is_device_known(self, username: str, device_id: str, ip_address: str) -> bool:
        """Kiểm tra device/IP đã biết chưa"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT 1 FROM user_devices 
                    WHERE username=? AND device_id=? AND ip_address=?
                    LIMIT 1
                ''', (username, device_id, ip_address))
                return cursor.fetchone() is not None
        
        except Exception as e:
            logger.error(f"Error checking device: {e}")
            return False
    
    def get_failed_attempts(self, username: str, hours: int = 24) -> int:
        """Đếm số lần đăng nhập sai gần đây"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT COUNT(*) FROM login_history 
                    WHERE username=? 
                    AND status='failed'
                    AND timestamp > datetime('now', '-' || ? || ' hours')
                ''', (username, hours))
                result = cursor.fetchone()
                return result[0] if result else 0
        
        except Exception as e:
            logger.error(f"Error getting failed attempts: {e}")
            return 0
    
    def get_login_history(self, username: str = None, limit: int = 50) -> list:
        """Lấy lịch sử đăng nhập gần đây"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                if username:
                    cursor.execute('''
                        SELECT * FROM login_history 
                        WHERE username=?
                        ORDER BY timestamp DESC
                        LIMIT ?
                    ''', (username, limit))
                else:
                    cursor.execute('''
                        SELECT * FROM login_history 
                        ORDER BY timestamp DESC
                        LIMIT ?
                    ''', (limit,))
                
                columns = [description[0] for description in cursor.description]
                return [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        except Exception as e:
            logger.error(f"Error retrieving login history: {e}")
            return []
    
    def export_training_data(self, output_path: str = 'data/training_data.csv'):
        """Xuất dữ liệu từ DB để huấn luyện lại model"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT hour, known_device, known_ip, failed_attempts, mfa_verified as label
                    FROM login_history
                    WHERE status='success'
                    LIMIT 1000
                ''')
                
                rows = cursor.fetchall()
                if not rows:
                    logger.warning("No training data available")
                    return False
                
                import csv
                Path(output_path).parent.mkdir(parents=True, exist_ok=True)
                with open(output_path, 'w', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerow(['hour', 'known_device', 'known_ip', 'failed_attempts', 'label'])
                    writer.writerows(rows)
                
                logger.info(f"✓ Training data exported to {output_path}")
                return True
        
        except Exception as e:
            logger.error(f"Error exporting training data: {e}")
            return False
