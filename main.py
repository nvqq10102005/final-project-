import logging
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from datetime import datetime
from pydantic import BaseModel
import hashlib
import io
import base64
import qrcode
from urllib.parse import quote_plus
from fastapi import Form, Body
import pandas as pd

# cache for unique values to encode categorical demo inputs
_unique_values_cache = {}

def _get_unique_values(column: str):
    """Return unique values list for a CSV column, caching results."""
    if column in _unique_values_cache:
        return _unique_values_cache[column]
    # prefer augmented 50k set if it exists
    base = os.path.join(os.path.dirname(__file__), 'data')
    csv_path = os.path.join(base, 'ZeroTrust_Auth_Dataset_50k.csv')
    if not os.path.exists(csv_path):
        csv_path = os.path.join(base, 'ZeroTrust_Auth_Dataset_10k.csv')
    try:
        df = pd.read_csv(csv_path)
        vals = df[column].dropna().unique().tolist()
    except Exception:
        vals = []
    _unique_values_cache[column] = vals
    return vals


def encode_category(val, column: str):
    """Attempt integer conversion; if not possible, map string to index in unique list."""
    if val is None:
        return 0
    try:
        return int(val)
    except (ValueError, TypeError):
        uniques = _get_unique_values(column)
        try:
            return uniques.index(val)
        except ValueError:
            return 0


def _demo_csv_path():
    """Return file path for demo dataset, preferring augmented 50k when available."""
    base = os.path.join(os.path.dirname(__file__), 'data')
    p50 = os.path.join(base, 'ZeroTrust_Auth_Dataset_50k.csv')
    if os.path.exists(p50):
        return p50
    return os.path.join(base, 'ZeroTrust_Auth_Dataset_10k.csv')

import os
import json


# Additional notes: passwords are hashed with sha256 for demo. Use bcrypt in production.

# Import các module core
from core.model_ai import RiskScorer
from core.mfa_handler import MFAHandler
from core.database import LoginDatabase

# Cấu hình logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Khởi tạo FastAPI
app = FastAPI(
    title="Zero-Trust AI-MFA",
    description="Adaptive Authentication with Risk Scoring",
    version="1.0.0"
)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Khởi tạo các component
risk_scorer = RiskScorer()
mfa_handler = MFAHandler()
db = LoginDatabase()

# Lưu session (trong production dùng Redis)
sessions = {}  # {session_id: {username, device_id, ip, status, timestamp}}

# ============= Request Models =============

class LoginRequest(BaseModel):
    username: str
    password: str
    device_id: str
    user_agent: str = ""

class MFAVerifyRequest(BaseModel):
    session_id: str
    code: str

class SetupMFARequest(BaseModel):
    username: str

class RegisterRequest(BaseModel):
    username: str
    password: str
    device_id: str

class ConfirmMFARequest(BaseModel):
    username: str
    device_id: str
    code: str

class ChangePasswordRequest(BaseModel):
    username: str
    old_password: str
    new_password: str

# ============= Helper Functions =============

def generate_session_id(username: str, timestamp: str) -> str:
    """Tạo session ID"""
    data = f"{username}:{timestamp}"
    return hashlib.sha256(data.encode()).hexdigest()[:16]

def get_client_ip(request: Request) -> str:
    """Lấy IP client từ request"""
    # Nếu phía sau proxy
    if "x-forwarded-for" in request.headers:
        return request.headers["x-forwarded-for"].split(",")[0].strip()
    return request.client.host if request.client else "0.0.0.0"

def create_login_context(request: Request, device_id: str, username: str, device_type: int = 0, location: int = 0) -> dict:
    """Tạo context từ request để dự đoán rủi ro

    Note: For production you may extract device_type/location from user/device records.
    """
    ip_address = get_client_ip(request)
    now = datetime.now()

    # Kiểm tra device đã biết chưa (device_type/location are separate encoded features)
    known_device = 1 if db.is_device_known(username, device_id, ip_address) else 0

    context = {
        'hour': now.hour,
        'known_device': known_device,
        'device_type': int(device_type),
        'location': int(location),
        'ip_address': ip_address,
        'device_id': device_id,
        'user_agent': request.headers.get('user-agent', '')
    }

    return context

# ============= API Endpoints =============

@app.get("/", response_class=HTMLResponse)
async def home():
    """Trang chủ - chuyển hướng đến trang login"""
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url='/login')


@app.get("/login", response_class=HTMLResponse)
async def login_page():
    """Login-only page without demo panel"""
    with open("static/login.html", "r", encoding="utf-8") as f:
        return f.read()

@app.post("/api/register")
async def register(request_data: RegisterRequest, request: Request):
    """Tạo tài khoản mới + trả về QR để scan vào Google Authenticator"""
    username = request_data.username.strip()
    password = request_data.password.strip()
    device_id = request_data.device_id.strip()

    if not username or not password:
        raise HTTPException(status_code=400, detail="Username/password required")

    # Hash password (demo). Use bcrypt in production.
    password_hash = hashlib.sha256(password.encode()).hexdigest()

    created = db.create_user(username, password_hash)
    if not created:
        raise HTTPException(status_code=400, detail="User already exists")

    # Generate secret and persist
    secret = mfa_handler.generate_secret(username)
    db.set_user_secret(username, secret)

    # Generate provisioning URI and offline QR image (base64) for immediate display
    uri = mfa_handler.get_totp_provisioning_uri(username)

    try:
        qr = qrcode.QRCode(version=1, box_size=8, border=4)
        qr.add_data(uri)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        qr_base64 = base64.b64encode(buf.getvalue()).decode()
        qr_url = f"data:image/png;base64,{qr_base64}"
    except Exception:
        # Fallback to Google Chart API if local generation fails
        qr_url = f"https://chart.googleapis.com/chart?chs=200x200&cht=qr&chl={quote_plus(uri)}"

    # Record device (not trusted until confirm)
    ip = get_client_ip(request)
    db.record_device(username, device_id, ip)
    db.record_login({
        'username': username,
        'ip_address': ip,
        'device_id': device_id,
        'status': 'mfa_setup'
    })

    return JSONResponse(status_code=201, content={
        'status': 'ok',
        'message': 'Account created. Scan QR with Google Authenticator',
        'otpauth_uri': uri,
        'qr_url': qr_url,
        'username': username
    })


@app.post("/api/login")
async def login(request: Request, data: dict = Body(...)):
    """Flexible login handler that supports a 'demo_context' payload from the UI demo panel.

    If 'demo_context' is provided in the JSON body, the server will use that context
    to compute risk and decide MFA (useful for the control panel demo). Otherwise
    it falls back to the normal flow: validate credentials, build real context, and score.
    """
    username = (data.get('username') or '').strip()
    password = data.get('password', '')
    device_id = (data.get('device_id') or '').strip()
    demo_context = data.get('demo_context')
    user_agent = data.get('user_agent', '')

    logger.info(f"Login attempt - User: {username}, Device: {device_id}, demo={bool(demo_context)}")

    if not username:
        raise HTTPException(status_code=400, detail="Username required")

    # Build context from demo panel if present
    if demo_context:
        # encode categorical fields to integers so model can accept them
        context = {
            'hour': int(demo_context.get('hour', datetime.now().hour)),
            'known_device': int(demo_context.get('known_device', 0)),
            'device_type': encode_category(demo_context.get('device_type', 0), 'Device_Type'),
            'location': encode_category(demo_context.get('location', 0), 'Location'),
            'ip_address': demo_context.get('ip_address', request.client.host if request.client else '0.0.0.0'),
            'device_id': demo_context.get('device_id', device_id),
            'user_agent': user_agent
        }
    else:
        # Regular flow: validate credentials then build context
        if not password:
            raise HTTPException(status_code=400, detail="Password required")

        user = db.get_user(username)
        if not user:
            logger.warning(f"Unknown user login attempt: {username}")
            db.record_login({
                'username': username,
                'ip_address': get_client_ip(request),
                'device_id': device_id,
                'status': 'failed'
            })
            raise HTTPException(status_code=401, detail="Invalid credentials")

        if hashlib.sha256(password.encode()).hexdigest() != user.get('password_hash'):
            logger.warning(f"Invalid password for {username}")
            db.record_login({
                'username': username,
                'ip_address': get_client_ip(request),
                'device_id': device_id,
                'status': 'failed'
            })
            raise HTTPException(status_code=401, detail="Invalid credentials")

        context = create_login_context(request, device_id, username)

    # Risk scoring
    risk_score = risk_scorer.predict_risk(context)
    safe_prob = 1.0 - risk_score
    logger.info(f"Risk score for {username}: {risk_score:.2%} (Safe: {safe_prob:.2%})")

    now = datetime.now()
    session_id = generate_session_id(username, now.isoformat())

    # Demo override: if demo_context asks to force MFA, honor it and require OTP
    if demo_context and demo_context.get('force_mfa'):
        logger.info(f"Demo override: forcing MFA for {username}")
        otp_code = mfa_handler.generate_current_code(username)
        sessions[session_id] = {
            'username': username,
            'device_id': context.get('device_id'),
            'ip_address': context.get('ip_address'),
            'status': 'mfa_pending',
            'timestamp': now,
            'otp_code': otp_code
        }
        db.record_login({
            'username': username,
            'hour': context.get('hour'),
            'known_device': context.get('known_device', 0),
            'device_type': context.get('device_type', 0),
            'location': context.get('location', 0),
            'risk_score': risk_score,
            'ip_address': context.get('ip_address'),
            'device_id': context.get('device_id'),
            'status': 'mfa_required',
            'mfa_required': 1,
            'forced_by_demo': 1
        })

        return JSONResponse(status_code=200, content={
            'status': 'mfa_required',
            'message': f'🔒 Demo override: MFA forced. Nhập mã OTP',
            'session_id': session_id,
            'otp_uri': mfa_handler.get_totp_provisioning_uri(username)
        })

    # If safe probability >= 90%, skip MFA and allow immediate login (demo bypass)
    if safe_prob >= 0.9:
        logger.info(f"Login allowed without MFA for {username} (Safe: {safe_prob:.2%}) - demo bypass")
        db.record_device(username, context.get('device_id', ''), context.get('ip_address', ''))
        db.record_login({
            'username': username,
            'hour': context.get('hour'),
            'known_device': context.get('known_device', 0),
            'device_type': context.get('device_type', 0),
            'location': context.get('location', 0),
            'risk_score': risk_score,
            'ip_address': context.get('ip_address'),
            'device_id': context.get('device_id'),
            'status': 'success',
            'mfa_required': 0,
            'mfa_verified': 0
        })

        return JSONResponse(status_code=200, content={
            'status': 'success',
            'message': f'✅ Đăng nhập thành công (Safe: {safe_prob:.1%}) - MFA bypassed',
            'session_id': session_id,
            'username': username,
            'bypass_mfa': True
        })

    # >>> inverted decision: low risk triggers MFA, high risk allows immediate login
    if risk_score <= 0.5:
        logger.info(f"MFA required for {username} (low risk: {risk_score:.2%})")
        otp_code = mfa_handler.generate_current_code(username)
        sessions[session_id] = {
            'username': username,
            'device_id': context.get('device_id'),
            'ip_address': context.get('ip_address'),
            'status': 'mfa_pending',
            'timestamp': now,
            'otp_code': otp_code
        }
        db.record_login({
            'username': username,
            'hour': context.get('hour'),
            'known_device': context.get('known_device', 0),
            'device_type': context.get('device_type', 0),
            'location': context.get('location', 0),
            'risk_score': risk_score,
            'ip_address': context.get('ip_address'),
            'device_id': context.get('device_id'),
            'status': 'mfa_required',
            'mfa_required': 1
        })

        return JSONResponse(status_code=200, content={
            'status': 'mfa_required',
            'message': f'🔒 Đã phát hiện rủi ro thấp (Risk: {risk_score:.1%}). Nhập mã OTP',
            'session_id': session_id,
            'otp_uri': mfa_handler.get_totp_provisioning_uri(username)
        })
    else:
        logger.info(f"Login allowed without MFA for {username} (high risk: {risk_score:.2%})")
        db.record_device(username, context.get('device_id', ''), context.get('ip_address', ''))
        db.record_login({
            'username': username,
            'hour': context.get('hour'),
            'known_device': context.get('known_device', 0),
            'known_ip': context.get('known_ip', 0),
            'failed_attempts': context.get('failed_attempts', 0),
            'risk_score': risk_score,
            'ip_address': context.get('ip_address'),
            'device_id': context.get('device_id'),
            'status': 'success',
            'mfa_required': 0,
            'mfa_verified': 1
        })

        return JSONResponse(status_code=200, content={
            'status': 'success',
            'message': f'✅ Đăng nhập thành công (Risk: {risk_score:.1%})',
            'session_id': session_id,
            'username': username
        })

@app.post("/api/verify-mfa")
async def verify_mfa(request_data: MFAVerifyRequest):
    """Xác thực mã OTP cho session MFA đang chờ"""
    session_id = request_data.session_id
    code = request_data.code.strip()
    
    logger.info(f"MFA verification attempt - Session: {session_id}")
    
    # Kiểm tra session
    if session_id not in sessions:
        logger.warning(f"Invalid session: {session_id}")
        raise HTTPException(status_code=401, detail="Session expired or invalid")
    
    session = sessions[session_id]
    username = session['username']
    
    # Xác thực OTP
    result = mfa_handler.verify_code(username, code)
    
    if result['valid']:
        logger.info(f"✓ MFA verified for {username}")
        
        # Ghi nhận thành công
        db.set_device_trusted(username, session['device_id'], session['ip_address'], is_trusted=1)
        
        db.record_login({
            'username': username,
            'ip_address': session['ip_address'],
            'device_id': session['device_id'],
            'mfa_required': 1,
            'mfa_verified': 1,
            'status': 'success'
        })
        
        # Cập nhật session
        session['status'] = 'authenticated'
        
        return JSONResponse(status_code=200, content={
            'status': 'success',
            'message': '✅ ' + result['message'],
            'username': username
        })
    else:
        logger.warning(f"❌ MFA failed for {username}: {result['message']}")
        
        # Ghi nhận thất bại
        db.record_login({
            'username': username,
            'ip_address': session['ip_address'],
            'device_id': session['device_id'],
            'mfa_required': 1,
            'mfa_verified': 0,
            'status': 'failed'
        })
        
        if result['remaining_attempts'] <= 0:
            # Xóa session nếu hết lần
            del sessions[session_id]
            logger.warning(f"Session {session_id} deleted (too many attempts)")
        
        return JSONResponse(status_code=401, content={
            'status': 'failed',
            'message': '❌ ' + result['message'],
            'remaining_attempts': result['remaining_attempts']
        })


@app.post('/api/confirm-mfa')
async def confirm_mfa(request_data: ConfirmMFARequest, request: Request):
    """Xác nhận mã MFA khi user đã scan QR và nhập mã lần đầu để đánh dấu device trusted"""
    username = request_data.username.strip()
    code = request_data.code.strip()
    device_id = request_data.device_id.strip()
    ip = get_client_ip(request)

    logger.info(f"Confirm MFA - User: {username}, Device: {device_id}")

    result = mfa_handler.verify_code(username, code)
    if result['valid']:
        db.set_device_trusted(username, device_id, ip, is_trusted=1)
        db.record_login({
            'username': username,
            'ip_address': ip,
            'device_id': device_id,
            'mfa_required': 1,
            'mfa_verified': 1,
            'status': 'success'
        })
        return JSONResponse(status_code=200, content={
            'status': 'ok',
            'message': 'Device trusted and MFA confirmed'
        })
    else:
        return JSONResponse(status_code=401, content={
            'status': 'failed',
            'message': result['message']
        })


@app.post('/api/change-password')
async def change_password(request_data: ChangePasswordRequest):
    username = request_data.username.strip()
    old_pw = request_data.old_password.strip()
    new_pw = request_data.new_password.strip()

    user = db.get_user(username)
    if not user:
        raise HTTPException(status_code=404, detail='User not found')

    if hashlib.sha256(old_pw.encode()).hexdigest() != user.get('password_hash'):
        raise HTTPException(status_code=401, detail='Old password invalid')

    db.update_password(username, hashlib.sha256(new_pw.encode()).hexdigest())
    return JSONResponse(status_code=200, content={'status':'ok','message':'Password updated'})


@app.get('/api/account')
async def get_account(username: str):
    user = db.get_user(username)
    if not user:
        raise HTTPException(status_code=404, detail='User not found')
    # Masked password info (never return plain password)
    last = db.get_login_history(username, limit=1)
    last_login = last[0]['timestamp'] if last else None
    return JSONResponse(status_code=200, content={
        'status': 'ok',
        'username': username,
        'mfa_enabled': user.get('mfa_enabled', False),
        'last_login': last_login
    })

@app.post("/api/setup-mfa")
async def setup_mfa(request_data: SetupMFARequest):
    """
    Lấy QR code để setup MFA lần đầu
    """
    username = request_data.username.strip()
    
    logger.info(f"MFA setup requested for {username}")
    
    uri = mfa_handler.get_totp_provisioning_uri(username)
    
    return JSONResponse(status_code=200, content={
        'status': 'ok',
        'message': 'Scan QR code với Google Authenticator',
        'otpauth_uri': uri,
        'username': username
    })


@app.get('/demo', response_class=HTMLResponse)
async def demo_page():
    """Demo UI: 2-table simulator"""
    with open("static/demo.html", "r", encoding="utf-8") as f:
        return f.read()


@app.get('/forgot', response_class=HTMLResponse)
async def forgot_page():
    """Forgot password placeholder page"""
    with open("static/forgot.html", "r", encoding="utf-8") as f:
        return f.read()


@app.get('/api/demo-rows')
async def get_demo_rows(limit: int = 100):
    """Return sample rows from dataset for the demo selector"""
    csv_path = _demo_csv_path()
    try:
        df = pd.read_csv(csv_path)
        cols = ['Timestamp','IP_Address','Device_Type','Location','Is_Known_Device','Target_Class']
        df = df[cols].head(limit)
        rows = df.to_dict(orient='records')
        return JSONResponse(status_code=200, content={'status':'ok','count':len(rows),'data':rows})
    except Exception as e:
        logger.error(f"Error loading demo rows: {e}")
        raise HTTPException(status_code=500, detail='Unable to load demo data')


@app.post('/api/demo-login')
async def demo_login(payload: dict):
    """Evaluate a selected dataset row and return the risk score only.

    NOTE: Selecting a sample in the demo should NOT perform authentication. The UI should
    prompt the user to use the regular login form with the chosen sample parameters.
    """
    ts = payload.get('Timestamp', '')
    ip = payload.get('IP_Address', '')
    device_type = payload.get('Device_Type', 0)
    location = payload.get('Location', 0)
    # encode text categories if provided
    device_type = encode_category(device_type, 'Device_Type')
    location = encode_category(location, 'Location')
    known_device_raw = payload.get('Is_Known_Device', False)
    username = payload.get('username', 'demo_user')

    known_device = 1 if str(known_device_raw).lower() in ['true', '1', 'yes'] else 0

    try:
        hour = int(str(ts).split(':')[0])
    except Exception:
        hour = datetime.now().hour

    context = {
        'hour': hour,
        'known_device': known_device,
        'device_type': int(device_type),
        'location': int(location),
        'ip_address': ip,
    }

    risk_score = risk_scorer.predict_risk(context)
    safe_prob = 1.0 - risk_score
    logger.info(f"Demo sample evaluated - Risk: {risk_score:.2%} | Safe: {safe_prob:.2%}")

    return JSONResponse(status_code=200, content={
        'status': 'ok',
        'message': 'Sample evaluated. Use the login form to attempt authentication with these parameters.',
        'risk_score': risk_score,
        'safe_probability': safe_prob,
        'context': context
    })


@app.get('/api/demo-trends')
async def demo_trends():
    """Return aggregated trends from the full CSV dataset"""
    csv_path = _demo_csv_path()
    try:
        df = pd.read_csv(csv_path)
        # Extract hour from Timestamp
        df['hour'] = df['Timestamp'].astype(str).str.split(':').str[0].astype(int)

        hourly = df['hour'].value_counts().sort_index().to_dict()
        locations = df['Location'].value_counts().to_dict()
        devices = df['Device_Type'].value_counts().to_dict()
        target = df['Target_Class'].value_counts().to_dict()
        known = df['Is_Known_Device'].value_counts().to_dict()

        return JSONResponse(status_code=200, content={
            'status': 'ok',
            'total': len(df),
            'hourly': hourly,
            'locations': locations,
            'devices': devices,
            'known_device': known,
            'target_class': target
        })
    except Exception as e:
        logger.error(f"Error computing demo trends: {e}")
        raise HTTPException(status_code=500, detail='Unable to compute trends')


@app.get('/api/demo-unique-values')
async def demo_unique_values():
    """Return unique values for filter dropdowns"""
    csv_path = _demo_csv_path()
    try:
        df = pd.read_csv(csv_path)
        hours = sorted(df['Timestamp'].astype(str).str.split(':').str[0].astype(int).unique().tolist())
        locations = sorted(df['Location'].dropna().unique().tolist())
        devices = sorted(df['Device_Type'].dropna().unique().tolist())
        targets = sorted(df['Target_Class'].dropna().unique().tolist())
        known = sorted(df['Is_Known_Device'].astype(str).dropna().unique().tolist())

        return JSONResponse(status_code=200, content={
            'status': 'ok',
            'hours': hours,
            'locations': locations,
            'devices': devices,
            'targets': targets,
            'known_values': known
        })
    except Exception as e:
        logger.error(f"Error loading unique values: {e}")
        raise HTTPException(status_code=500, detail='Unable to load unique values')


@app.get('/api/demo-sample-row')
async def demo_sample_row(hour: int = None, device_type: str = None, location: str = None, is_known: str = None, target: str = None):
    """Return a sample row matching provided filters (random if multiple)"""
    csv_path = _demo_csv_path()
    try:
        df = pd.read_csv(csv_path)
        # Apply filters
        if hour is not None:
            df = df[df['Timestamp'].astype(str).str.split(':').str[0].astype(int) == int(hour)]
        if device_type:
            df = df[df['Device_Type'] == device_type]
        if location:
            df = df[df['Location'] == location]
        if is_known is not None:
            df = df[df['Is_Known_Device'].astype(str).str.lower() == str(is_known).lower()]
        if target:
            df = df[df['Target_Class'] == target]

        if df.empty:
            raise HTTPException(status_code=404, detail='No matching sample')

        sample = df.sample(n=1).iloc[0]
        cols = ['Timestamp','IP_Address','Device_Type','Location','Is_Known_Device','Target_Class']
        row = {}
        for c in cols:
            val = sample[c]
            # Convert numpy scalar types to native Python types
            if hasattr(val, 'item'):
                try:
                    val = val.item()
                except Exception:
                    val = str(val)
            # Fallback: ensure JSON serializable by converting to str when necessary
            if isinstance(val, (int, float, str, bool)):
                row[c] = val
            else:
                row[c] = str(val)

        return JSONResponse(status_code=200, content={'status':'ok','row':row})

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error selecting sample row: {e}")
        raise HTTPException(status_code=500, detail='Unable to select sample')


# New endpoint to fetch model training metrics
@app.get('/api/model-metrics')
async def model_metrics():
    """Return latest model metrics saved during training"""
    metrics_path = os.path.join(os.path.dirname(__file__), 'data', 'model_metrics.json')
    if not os.path.exists(metrics_path):
        raise HTTPException(status_code=404, detail='Model metrics not available')
    try:
        with open(metrics_path, 'r') as mf:
            stats = json.load(mf)
        return JSONResponse(status_code=200, content={'status':'ok', 'metrics': stats})
    except Exception as e:
        logger.error(f"Error loading model metrics: {e}")
        raise HTTPException(status_code=500, detail='Unable to load metrics')

# Optional endpoint to retrain the model on demand
@app.post('/api/train-model')
async def train_model_api():
    """Trigger model training on the server and return new metrics"""
    try:
        # call training script programmatically
        from data import train_model as tm
        df = tm.load_training_data_from_csv()
        _, metrics = tm.train_model(df)
        return JSONResponse(status_code=200, content={'status':'ok','metrics': metrics})
    except Exception as e:
        logger.error(f"Error retraining model: {e}")
        raise HTTPException(status_code=500, detail='Training failed')
        return JSONResponse(status_code=200, content={'status':'ok','row':row})
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting demo sample row: {e}")
        raise HTTPException(status_code=500, detail='Unable to fetch sample row')


@app.get("/api/login-history")
async def get_login_history(username: str = None, limit: int = 50):
    """Lấy lịch sử đăng nhập"""
    history = db.get_login_history(username, limit)
    return JSONResponse(status_code=200, content={
        'status': 'ok',
        'count': len(history),
        'data': history
    })

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return JSONResponse(status_code=200, content={
        'status': 'ok',
        'message': 'Zero-Trust AI-MFA is running',
        'timestamp': datetime.now().isoformat()
    })

# ============= Error Handlers =============

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Xử lý HTTP exceptions"""
    logger.warning(f"HTTPException: {exc.status_code} - {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            'status': 'error',
            'message': exc.detail,
            'timestamp': datetime.now().isoformat()
        }
    )

# catch-all for unhandled exceptions so client always receives JSON
@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    """Return JSON for any uncaught errors and log full traceback."""
    logger.error(f"Unhandled exception during request {request.url}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            'status': 'error',
            'message': 'Internal server error',
            'details': str(exc),
            'timestamp': datetime.now().isoformat()
        }
    )

# ============= Startup Event =============

@app.on_event("startup")
async def startup_event():
    """Sự kiện khởi động ứng dụng"""
    logger.info("="*60)
    logger.info("🚀 Zero-Trust AI-MFA Server Starting")
    logger.info("="*60)
    logger.info("✓ Random Forest Model loaded")
    logger.info("✓ MFA Handler initialized")
    logger.info("✓ Database connected")
    # Load persisted MFA secrets from DB into handler (so restarts don't break existing users)
    try:
        # naive scan of recent users - in production implement a proper loader
        cursor_users = None
        # Attempt to load a few user secrets
        for u_row in db.get_login_history(limit=100):
            uname = u_row.get('username')
            if not uname:
                continue
            secret = db.get_user_secret(uname)
            if secret:
                mfa_handler.user_secrets[uname] = secret
                logger.info(f"✓ Loaded MFA secret for {uname}")
    except Exception:
        pass
    logger.info("Ready to accept requests!")
    logger.info("="*60)

@app.on_event("shutdown")
async def shutdown_event():
    """Sự kiện tắt ứng dụng"""
    logger.info("Shutting down Zero-Trust AI-MFA Server...")
    logger.info("Goodbye!")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
    # Startup complete. Removed leftover debug output to avoid NameError on shutdown.
    # Application ready.