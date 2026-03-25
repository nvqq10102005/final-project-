# 🚀 Quick Start Guide - Zero-Trust AI-MFA

## 📋 Yêu Cầu

- Python 3.8+
- pip

## ⚡ Bước 1: Setup (2 phút)

```bash
# 1. Cài đặt dependencies
pip install -r requirements.txt

# 2. Huấn luyện model Random Forest
python data/train_model.py

# ✓ Output:
# ✓ Model trained successfully!
# ✓ Model saved to data/risk_model.pkl
```

## 🎯 Bước 2: Chạy Server (1 phút)

```bash
# Khởi động FastAPI server
python main.py

# ✓ Output:
# ✓ Uvicorn running on http://0.0.0.0:8000
# ✓ Random Forest Model loaded
# ✓ Database connected
```

## 🌐 Bước 3: Mở Trình Duyệt (1 phút)

```
http://localhost:8000
```

---

## 🧪 Test Scenarios

### Scenario 1: Đăng Nhập Bình Thường (No MFA)
```
Username: admin
Password: pass123
Device ID: [Tự động tạo]

→ Risk Score: ~15%
→ ✅ Đăng nhập thành công (không cần OTP)
```

### Scenario 2: Phát Hiện Rủi Cao (Require MFA)

**Cách kích hoạt:**
1. Chạy: `python data/train_model.py` → Xem test cases
2. Thay `hour` = 2 (khuya)
3. Thay `known_device` = 0 (device mới)
4. Thay `known_ip` = 0 (IP mới)

→ Risk Score: ~80%
→ ⚠️ Yêu cầu nhập OTP
→ Dùng Google Authenticator để lấy mã

**Lấy mã OTP:**
1. Đăng nhập tại trang login → Sẽ nhân QR code URI
2. Scan vào Google Authenticator / Authy / MS Authenticator
3. App sẽ sinh mã 6 ký số tự động
4. Nhập vào trang MFA

---

## 📁 File Cấu Trúc

```
Final_project/
├── core/
│   ├── model_ai.py          ← Random Forest predictions
│   ├── mfa_handler.py       ← OTP logic
│   └── database.py          ← SQLite storage
│
├── data/
│   ├── train_model.py       ← Model training script
│   └── risk_model.pkl       ← Model file (auto-created)
│
├── static/
│   ├── index.html           ← Login page
│   └── mfa.html             ← OTP page
│
├── main.py                  ← FastAPI app
├── requirements.txt         ← Dependencies
├── README.md                ← Full docs
└── QUICK_START.md          ← This file
```

---

## 🔑 API Calls (cURL)

### Test Login
```bash
curl -X POST http://localhost:8000/api/login \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "pass123",
    "device_id": "device001",
    "user_agent": "curl"
  }'
```

### Verify OTP
```bash
curl -X POST http://localhost:8000/api/verify-mfa \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "YOUR_SESSION_ID",
    "code": "123456"
  }'
```

### Check Health
```bash
curl http://localhost:8000/api/health
```

---

## 🆘 Common Issues

| Vấn đề | Giải Pháp |
|--------|-----------|
| `ModuleNotFoundError: No module named 'fastapi'` | `pip install -r requirements.txt` |
| `FileNotFoundError: Model không tồn tại` | `python data/train_model.py` |
| `Address already in use` | `python main.py --port 8080` |
| `Database is locked` | `rm data/login_history.db` → khởi động lại |

---

## 📊 Risk Scoring

### Input Features
- **hour** (0-23): Giờ đăng nhập
- **known_device** (0/1): Device quen?
- **known_ip** (0/1): IP quen?
- **failed_attempts** (0+): Lần sai 24h

### Output Decision
```
Risk Score > 0.5 → ⚠️ Require MFA
Risk Score < 0.5 → ✅ Allow directly
```

---

## 🎓 Learning Resources

1. **Random Forest Model** → `core/model_ai.py` (đầy comments)
2. **OTP Implementation** → `core/mfa_handler.py`
3. **Database Queries** → `core/database.py`
4. **Frontend Logic** → `static/index.html` + `mfa.html`

---

## 📱 Test với Authenticator Apps

### Setup MFA (After 1st Login Attempt)

**Step 1:** Copy QR URI từ response
```
otpauth://totp/Zero-Trust-MFA:user@zero-trust-mfa.local?secret=...
```

**Step 2:** Scan với một trong các app:
- Google Authenticator
- Microsoft Authenticator
- Authy
- 1Password

**Step 3:** App sẽ sinh mã 6 ký số
```
Example: 523487 (mỗi 30 giây)
```

**Step 4:** Nhập vào trang MFA

---

## 🎯 Next Steps

1. ✅ Chạy `python data/train_model.py`
2. ✅ Chạy `python main.py`
3. ✅ Mở `http://localhost:8000`
4. ✅ Test login + OTP flow
5. 📖 Đọc `README.md` để hiểu chi tiết

---

## 💡 Tips

- **Debug mode**: Xem `main.py` logs để debug
- **Database**: `data/login_history.db` (SQLite, có thể xem với DBeaver)
- **Model**: `data/risk_model.pkl` (Trained model, không sửa trực tiếp)
- **Configs**: Tất cả cố định trong code (không cần .env)

---

**Let's Go! 🚀**
