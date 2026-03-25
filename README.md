# Zero-Trust AI-MFA

Hệ thống xác thực thích ứng (Adaptive Authentication) sử dụng Random Forest AI để dự đoán rủi ro đăng nhập và yêu cầu MFA khi cần thiết.

## 🎯 Tính Năng Chính

### 1. **Đánh Giá Rủi Ro Thông Minh (Risk Scoring)**
- Sử dụng mô hình **Random Forest** để phân tích nguy hiểm
- Xem xét 4 yếu tố:
  - ⏰ **Giờ đăng nhập**: Phát hiện đăng nhập ngoài giờ thông thường (khuya)
  - 🖥️ **Device quen/mới**: Kiểm tra thiết bị đã dùng trước đó chưa
  - 📍 **IP quen/mới**: Phát hiện IP address lạ
  - ❌ **Lần sai gần đây**: Đếm các nỗ lực đăng nhập sai trong 24h

### 2. **Xác Thực MFA Thích Ứng**
- **OTP (One-Time Password)**: Sử dụng TOTP (Time-based) từ PyOTP
- Chỉ yêu cầu OTP khi rủi ro > 50%
- Tự động khóa tài khoản sau 3 lần sai (5 phút lockout)
- Hỗ trợ Google Authenticator, Microsoft Authenticator, Authy

### 3. **Device Fingerprinting**
- Tạo mã định danh thiết bị dựa trên:
  - User Agent
  - Độ phân giải màn hình
  - Múi giờ
  - Ngôn ngữ
  - Canvas fingerprint

### 4. **Lưu Lịch Sử (Audit Log)**
- SQLite database lưu trữ:
  - Tất cả nỗ lực đăng nhập
  - Rủi ro được dự đoán
  - Trạng thái MFA
  - IP/Device info
- Dữ liệu dùng để huấn luyện lại model

---

## 📁 Cấu Trúc Project

```
zero-trust-ai-mfa/
│
├── core/
│   ├── model_ai.py         # Random Forest risk prediction
│   ├── mfa_handler.py      # OTP generation & verification
│   └── database.py         # SQLite login history
│
├── data/
│   ├── train_model.py      # Model training script
│   └── risk_model.pkl      # Trained model (auto-generated)
│
├── static/
│   ├── index.html          # Login page
│   └── mfa.html            # OTP verification page
│
├── main.py                 # FastAPI application
├── requirements.txt        # Python dependencies
└── README.md              # This file
```

---

## 🚀 Cài Đặt & Chạy

### 1. **Chuẩn Bị Môi Trường**

```bash
# Clone/Extract project
cd zero-trust-ai-mfa

# Tạo virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Cài đặt dependencies
pip install -r requirements.txt
```

### 2. **Huấn Luyện Model (Lần Đầu)**

```bash
python data/train_model.py
```

**Output:**
```
Training data created:
  - Normal logins (Label=0): 22
  - Risky logins (Label=1): 23
  - Total samples: 45

Training Random Forest model...
✓ Model trained successfully!
  - Training accuracy: 95.24%
  - Test accuracy: 90.00%

Feature Importance:
  - hour: 25.43%
  - known_device: 23.15%
  - known_ip: 21.89%
  - failed_attempts: 29.53%

✓ Model saved to data/risk_model.pkl
```

### 3. **Chạy Server**

```bash
python main.py
```

**Output:**
```
✓ Uvicorn running on http://0.0.0.0:8000
✓ Random Forest Model loaded
✓ MFA Handler initialized
✓ Database connected
Ready to accept requests!
```

### 4. **Mở Trình Duyệt**

```
http://localhost:8000
```

---

## 🔐 Quy Trình Đăng Nhập

### Scenario 1: Rủi Ro Thấp (Truy Cập Trực Tiếp)

```
User (Tối 2 chiều, Device quen, IP quen, 0 sai)
    ↓
✓ Risk Score: 15% < 50%
    ↓
✅ Đăng nhập thành công (không cần OTP)
```

### Scenario 2: Rủi Ro Cao (Yêu Cầu MFA)

```
User (Lúc 2 sáng, Device mới, IP mới, 2 sai)
    ↓
⚠️ Risk Score: 85% > 50%
    ↓
📱 Gửi mã OTP
    ↓
User nhập mã 6 ký số
    ↓
✅ Xác thực thành công → Đăng nhập
```

---

## 📊 Risk Scoring Logic

### Dữ Liệu Đầu Vào

| Feature | Giá Trị | Ý Nghĩa |
|---------|--------|--------|
| hour | 0-23 | Giờ trong ngày |
| known_device | 0/1 | Device đã dùng trước: 0=mới, 1=quen |
| known_ip | 0/1 | IP đã dùng trước: 0=mới, 1=quen |
| failed_attempts | 0+ | Số lần sai trong 24h gần đây |

### Random Forest Model

```python
# Training data
Normal (Safe):
- [10, 1, 1, 0] → 0 (Sáng, device quen, IP quen, 0 sai)
- [14, 1, 1, 1] → 0 (Chiều, device quen, IP quen, 1 sai)

Risky (Threat):
- [2, 0, 0, 0]  → 1 (2 sáng, device mới, IP mới, 0 sai)
- [8, 0, 0, 3]  → 1 (Sáng, device mới, 3 sai)
```

### Output (Risk Probability)

```python
predict_proba([14, 1, 1, 0]) 
→ [0.92, 0.08]  # Safe: 92%, Risk: 8%

predict_proba([2, 0, 0, 3]) 
→ [0.15, 0.85]  # Safe: 15%, Risk: 85%
```

---

## 🔑 OTP (One-Time Password)

### TOTP (Time-based OTP)

- **Thuật toán**: HMAC-SHA1 + Time window
- **Thời gian**: 30 giây mỗi mã
- **Độ dài**: 6 ký số
- **Tolerance**: ±1 window (±30 giây)

### Cách Sử Dụng

1. **Setup lần đầu**:
   ```
   Scan QR code → otpauth://totp/Zero-Trust-MFA:user@...
   ```

2. **Nhập mã**:
   ```
   Google Authenticator → 123456
   ```

3. **Xác thực**:
   ```
   Server verify(secret, "123456") → ✓ Valid
   ```

### Security Features

- ✅ Khóa tạm thời sau 3 lần sai (5 phút lockout)
- ✅ Mã tự động hết hạn sau 30 giây
- ✅ Không lưu mã OTP trong database
- ✅ Secret key lưu an toàn

---

## 💾 Database Schema

### Table: `login_history`

```sql
CREATE TABLE login_history (
    id INTEGER PRIMARY KEY,
    username TEXT,
    timestamp DATETIME,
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
```

### Table: `user_devices`

```sql
CREATE TABLE user_devices (
    id INTEGER PRIMARY KEY,
    username TEXT,
    device_id TEXT,
    ip_address TEXT,
    first_seen DATETIME,
    last_seen DATETIME,
    is_trusted INTEGER
)
```

---

## 🔌 API Endpoints

### 1. **POST /api/login**

Đăng nhập với username/password

**Request:**
```json
{
    "username": "john_doe",
    "password": "password123",
    "device_id": "abc123def456",
    "user_agent": "Mozilla/5.0..."
}
```

**Response (Success - No MFA):**
```json
{
    "status": "success",
    "message": "✅ Đăng nhập thành công (Risk: 15%)",
    "session_id": "a1b2c3d4e5f6g7h8"
}
```

**Response (Risk High - MFA Required):**
```json
{
    "status": "mfa_required",
    "message": "🔒 Phát hiện bất thường (Risk: 85%). Nhập mã OTP",
    "session_id": "a1b2c3d4e5f6g7h8",
    "otp_uri": "otpauth://totp/Zero-Trust-MFA:john_doe@..."
}
```

### 2. **POST /api/verify-mfa**

Xác thực mã OTP

**Request:**
```json
{
    "session_id": "a1b2c3d4e5f6g7h8",
    "code": "123456"
}
```

**Response (Valid):**
```json
{
    "status": "success",
    "message": "✅ OTP hợp lệ - Đăng nhập thành công!",
    "username": "john_doe"
}
```

**Response (Invalid):**
```json
{
    "status": "failed",
    "message": "❌ OTP không chính xác. Còn 2 lần",
    "remaining_attempts": 2
}
```

### 3. **POST /api/setup-mfa**

Setup MFA lần đầu (lấy QR code)

**Request:**
```json
{
    "username": "john_doe"
}
```

**Response:**
```json
{
    "status": "ok",
    "message": "Scan QR code với Google Authenticator",
    "otpauth_uri": "otpauth://totp/Zero-Trust-MFA:john_doe@...",
    "username": "john_doe"
}
```

### 4. **GET /api/login-history**

Lấy lịch sử đăng nhập

**Request:**
```
GET /api/login-history?username=john_doe&limit=50
```

**Response:**
```json
{
    "status": "ok",
    "count": 5,
    "data": [
        {
            "id": 1,
            "username": "john_doe",
            "timestamp": "2024-01-30 14:30:45",
            "risk_score": 0.15,
            "status": "success",
            "ip_address": "192.168.1.1",
            "device_id": "abc123def456"
        }
    ]
}
```

### 5. **GET /api/health**

Health check

**Response:**
```json
{
    "status": "ok",
    "message": "Zero-Trust AI-MFA is running",
    "timestamp": "2024-01-30T14:30:45"
}
```

---

## 🧪 Test Scenarios

### Test 1: Bình Thường (Giờ hành chính)

```bash
curl -X POST http://localhost:8000/api/login \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "pass123",
    "device_id": "device001",
    "user_agent": "Chrome"
  }'
```

**Kết quả:**
- Risk: 10-20%
- Status: ✅ Success (No MFA)

### Test 2: Rủi Ro Cao (Device mới, khuya)

```bash
curl -X POST http://localhost:8000/api/login \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "pass123",
    "device_id": "device_new_unknown_999",
    "user_agent": "Safari"
  }'
```

**Kết quả:**
- Risk: 80%+
- Status: ⚠️ MFA Required

---

## 📈 Huấn Luyện Lại Model

Dùng dữ liệu từ `login_history` để huấn luyện lại model:

```python
from core.database import LoginDatabase

db = LoginDatabase()
db.export_training_data('data/training_data_new.csv')

# Sau đó chạy lại training
python data/train_model.py
```

---

## 🔒 Security Features

| Feature | Mô Tả |
|---------|-------|
| **Device Fingerprinting** | Xác định thiết bị duy nhất |
| **Adaptive MFA** | Chỉ yêu cầu OTP khi rủi ro cao |
| **Rate Limiting** | Khóa tài khoản sau 3 lần sai |
| **Audit Logging** | Ghi lại tất cả nỗ lực đăng nhập |
| **TOTP Security** | OTP tự động hết hạn sau 30s |
| **HTTPS Ready** | Sẵn sàng chạy trên HTTPS |

---

## 🛠️ Troubleshooting

### Lỗi 1: Model không tìm thấy

```
FileNotFoundError: Model không tồn tại: data/risk_model.pkl
```

**Giải pháp:**
```bash
python data/train_model.py
```

### Lỗi 2: Port 8000 đang được sử dụng

```bash
# Dùng port khác
python main.py --port 8080
```

### Lỗi 3: Database bị khóa

```bash
# Xóa database cũ
rm data/login_history.db

# Khởi động lại server
python main.py
```

---

## 📚 Tài Liệu Tham Khảo

- **FastAPI**: https://fastapi.tiangolo.com/
- **Scikit-learn Random Forest**: https://scikit-learn.org/stable/modules/ensemble.html#random-forests
- **PyOTP**: https://github.com/pyauth/pyotp
- **Zero Trust Architecture**: https://www.nist.gov/publications/zero-trust-architecture

---

## 👨‍💻 Author

**Zero-Trust AI-MFA Project**  
Một hệ thống xác thực hiện đại kết hợp AI và MFA

---

## 📝 License

MIT License - Tự do sử dụng, sửa đổi, và phân phối

---

## 💬 Support

Nếu gặp vấn đề, hãy:

1. Kiểm tra logs: `python main.py` (chế độ debug)
2. Xem troubleshooting ở trên
3. Kiểm tra requirements.txt đã cài đủ không

---

**Happy Coding! 🚀**
