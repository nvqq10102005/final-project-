import pyotp
import time
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class MFAHandler:
    """
    Xử lý tạo và xác thực mã OTP (One-Time Password)
    - Dùng TOTP (Time-based) từ PyOTP
    - Thời gian hiệu lực: 30 giây
    - Độ dài: 6 ký số
    """
    
    def __init__(self):
        # Secret keys lưu trữ cho mỗi user (trong thực tế nên lưu DB)
        # Format: {username: secret_key}
        self.user_secrets = {}
        self.failed_attempts = {}  # Track failed attempts
        self.max_attempts = 3
        self.lockout_duration = 300  # 5 phút
    
    def generate_secret(self, username: str) -> str:
        """
        Tạo secret key mới cho user (lần đầu tiên)
        Trong thực tế, lưu vào database
        """
        secret = pyotp.random_base32()
        self.user_secrets[username] = secret
        # Note: do not log secrets in production
        logger.info(f"✓ New secret generated for user: {username}")
        return secret
    
    def get_secret(self, username: str) -> str:
        """Lấy secret key của user từ DB/cache"""
        if username not in self.user_secrets:
            return self.generate_secret(username)
        return self.user_secrets[username]
    
    def get_totp_provisioning_uri(self, username: str, issuer: str = "Zero-Trust-MFA") -> str:
        """
        Tạo URI cho QR Code (để user scan vào Google Authenticator)
        Format: otpauth://totp/Zero-Trust-MFA:username@example.com?secret=...
        """
        secret = self.get_secret(username)
        totp = pyotp.TOTP(secret)
        uri = totp.provisioning_uri(
            name=f"{username}@zero-trust-mfa.local",
            issuer_name=issuer
        )
        return uri
    
    def generate_current_code(self, username: str) -> str:
        """Tạo mã OTP hiện tại cho user"""
        secret = self.get_secret(username)
        totp = pyotp.TOTP(secret)
        code = totp.now()
        # For demo we may show codes in logs, avoid this in production
        logger.debug(f"Generated OTP for {username}")
        return code
    
    def verify_code(self, username: str, code: str) -> dict:
        """
        Xác thực mã OTP
        
        Args:
            username: Tên user
            code: Mã 6 ký số người dùng nhập
        
        Returns:
            {
                'valid': bool,
                'message': str,
                'remaining_attempts': int (nếu sai)
            }
        """
        # Kiểm tra khóa tạm thời (lockout)
        if username in self.failed_attempts:
            # Use .get to avoid KeyError if 'lockout_until' not set yet
            lockout_time = self.failed_attempts[username].get('lockout_until')
            if lockout_time and datetime.now() < lockout_time:
                remaining = (lockout_time - datetime.now()).seconds
                logger.warning(f"User {username} locked out for {remaining}s")
                return {
                    'valid': False,
                    'message': f'Bị khóa. Thử lại sau {remaining} giây',
                    'remaining_attempts': 0
                }
            elif lockout_time and datetime.now() >= lockout_time:
                # Lockout expired, reset failed attempts
                del self.failed_attempts[username]
        
        # Xác thực mã
        secret = self.get_secret(username)
        totp = pyotp.TOTP(secret)
        
        # TOTP cho phép ±1 window (nghĩa là ±30s)
        is_valid = totp.verify(code, valid_window=1)
        
        if is_valid:
            # Xóa failed attempts
            if username in self.failed_attempts:
                del self.failed_attempts[username]
            
            logger.info(f"✓ OTP verified for {username}")
            return {
                'valid': True,
                'message': 'OTP hợp lệ - Đăng nhập thành công!',
                'remaining_attempts': self.max_attempts
            }
        else:
            # Tăng lần sai
            if username not in self.failed_attempts:
                self.failed_attempts[username] = {'count': 0}
            
            self.failed_attempts[username]['count'] += 1
            remaining = self.max_attempts - self.failed_attempts[username]['count']
            
            if remaining <= 0:
                # Khóa tài khoản tạm thời
                self.failed_attempts[username]['lockout_until'] = \
                    datetime.now() + timedelta(seconds=self.lockout_duration)
                logger.warning(f"Account {username} locked for {self.lockout_duration}s")
                return {
                    'valid': False,
                    'message': f'Sai OTP {self.max_attempts} lần. Khóa {self.lockout_duration}s',
                    'remaining_attempts': 0
                }
            else:
                logger.warning(f"Wrong OTP for {username}. Remaining: {remaining}")
                return {
                    'valid': False,
                    'message': f'OTP không chính xác. Còn {remaining} lần',
                    'remaining_attempts': remaining
                }

def create_mfa_handler():
    """Factory function"""
    return MFAHandler()
