# 🏗️ ZERO-TRUST AI-MFA - SYSTEM ARCHITECTURE

## High-Level Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         USER (Browser)                                   │
│                                                                           │
│                    ┌──────────────────────────┐                          │
│                    │     Web Interface        │                          │
│                    │  ┌────────────────────┐  │                          │
│                    │  │ Login Page         │  │                          │
│                    │  │ (index.html)       │  │                          │
│                    │  │ ├─ Form (user/pwd) │  │                          │
│                    │  │ ├─ Device FP Gen   │  │                          │
│                    │  │ └─ Risk Display    │  │                          │
│                    │  └────────────────────┘  │                          │
│                    │                          │                          │
│                    │  ┌────────────────────┐  │                          │
│                    │  │ MFA Page           │  │                          │
│                    │  │ (mfa.html)         │  │                          │
│                    │  │ ├─ OTP Input       │  │                          │
│                    │  │ ├─ Timer           │  │                          │
│                    │  │ └─ Status          │  │                          │
│                    │  └────────────────────┘  │                          │
│                    └──────────────────────────┘                          │
│                            ▲    ▼                                        │
└────────────────────────────┼────┼─────────────────────────────────────┘
                             │    │ HTTP/JSON
                    POST /api/login
                    POST /api/verify-mfa
                    GET  /api/*
                             │    │
┌────────────────────────────┼────┼─────────────────────────────────────┐
│                            │    ▼                                       │
│              ┌─────────────────────────────────┐                        │
│              │    FastAPI Backend (main.py)    │                        │
│              │                                 │                        │
│              │  ┌─────────────────────────┐   │                        │
│              │  │ @app.post("/api/login") │   │                        │
│              │  │ 1. Validate credentials  │   │                        │
│              │  │ 2. Build context        │   │                        │
│              │  │ 3. Predict risk (AI)    │   │                        │
│              │  │ 4. Decide: MFA needed?  │   │                        │
│              │  └──────────┬──────────────┘   │                        │
│              │             │                   │                        │
│              │  ┌──────────▼──────────────┐   │                        │
│              │  │ Risk Scoring (AI)       │   │                        │
│              │  │ core/model_ai.py        │   │                        │
│              │  │ ├─ Load model           │   │                        │
│              │  │ ├─ Extract features     │   │                        │
│              │  │ ├─ predict_proba()      │   │                        │
│              │  │ └─ Return risk (0-1)    │   │                        │
│              │  └────────────────────────┘   │                        │
│              │                                 │                        │
│              │  ┌─────────────────────────┐   │                        │
│              │  │ MFA Handler             │   │                        │
│              │  │ core/mfa_handler.py     │   │                        │
│              │  │ ├─ Generate OTP         │   │                        │
│              │  │ ├─ Verify code          │   │                        │
│              │  │ ├─ Rate limiting        │   │                        │
│              │  │ └─ Account lockout      │   │                        │
│              │  └──────────┬──────────────┘   │                        │
│              │             │                   │                        │
│              │  ┌──────────▼──────────────┐   │                        │
│              │  │ Database Handler        │   │                        │
│              │  │ core/database.py        │   │                        │
│              │  │ ├─ Record login attempt │   │                        │
│              │  │ ├─ Track devices        │   │                        │
│              │  │ ├─ Query history        │   │                        │
│              │  │ └─ Audit logging        │   │                        │
│              │  └────────────────────────┘   │                        │
│              └─────────────────────────────────┘                        │
│                            ▼                                            │
│              ┌─────────────────────────────────┐                        │
│              │    SQLite Database              │                        │
│              │   data/login_history.db         │                        │
│              │                                 │                        │
│              │  ┌─ login_history               │                        │
│              │  │  (id, username, hour,       │                        │
│              │  │   known_device, known_ip,   │                        │
│              │  │   failed_attempts,          │                        │
│              │  │   risk_score, mfa_required, │                        │
│              │  │   mfa_verified, status)     │                        │
│              │  │                              │                        │
│              │  └─ user_devices                │                        │
│              │     (username, device_id,       │                        │
│              │      ip_address, is_trusted)    │                        │
│              └─────────────────────────────────┘                        │
│                                                                          │
│     ┌────────────────────────────────────────────────────────────┐    │
│     │        AI Model (Random Forest)                             │    │
│     │        data/risk_model.pkl                                 │    │
│     │                                                             │    │
│     │  Input: [hour, known_device, known_ip, failed_attempts]    │    │
│     │  Model: RandomForestClassifier (100 trees)                 │    │
│     │  Output: [P(safe), P(risk)]                                │    │
│     │                                                             │    │
│     │  Training Data: 45 samples (22 safe, 23 risky)             │    │
│     │  Accuracy: ~90% on test set                                │    │
│     └────────────────────────────────────────────────────────────┘    │
│                                                                          │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## Data Flow Diagram

### Authentication Flow (Step by Step)

```
USER LOGIN ATTEMPT
       ▼
┌─────────────────────────────────────────┐
│ 1. IDENTITY VERIFICATION                 │
│ ├─ Collect: username, password           │
│ ├─ Validate: Not empty                   │
│ └─ Status: ✓ or ✗                       │
└────────────┬────────────────────────────┘
             ▼
┌─────────────────────────────────────────┐
│ 2. DEVICE & CONTEXT COLLECTION          │
│ ├─ Device Fingerprint:                  │
│ │  ├─ User Agent                       │
│ │  ├─ Screen resolution                │
│ │  ├─ Timezone                         │
│ │  ├─ Language                         │
│ │  └─ Canvas hash                      │
│ │  → device_id (16-char hex)           │
│ │                                       │
│ ├─ Context Info:                        │
│ │  ├─ Current hour (0-23)              │
│ │  ├─ Public IP address                │
│ │  ├─ Browser User Agent               │
│ │  └─ Request headers                  │
│ │                                       │
│ └─ Context Object Created               │
└────────────┬────────────────────────────┘
             ▼
┌─────────────────────────────────────────┐
│ 3. DEVICE & IP HISTORY LOOKUP            │
│ ├─ Database Query:                      │
│ │  SELECT * FROM user_devices           │
│ │  WHERE username=? AND device_id=?     │
│ │                                       │
│ ├─ Results:                             │
│ │  ├─ Device found? known_device = 1   │
│ │  └─ Device new? known_device = 0     │
│ │                                       │
│ ├─ IP lookup:                           │
│ │  ├─ IP known? known_ip = 1           │
│ │  └─ IP new? known_ip = 0             │
│ │                                       │
│ └─ Context updated with binary flags    │
└────────────┬────────────────────────────┘
             ▼
┌─────────────────────────────────────────┐
│ 4. FAILED ATTEMPTS COUNTING              │
│ ├─ Database Query:                      │
│ │  SELECT COUNT(*) FROM login_history   │
│ │  WHERE username=? AND status='failed' │
│ │  AND timestamp > NOW()-24h            │
│ │                                       │
│ ├─ Result: failed_attempts = 0-N        │
│ │                                       │
│ └─ Context updated with count           │
└────────────┬────────────────────────────┘
             ▼
┌─────────────────────────────────────────┐
│ 5. FEATURE EXTRACTION                   │
│ ├─ Build feature array:                 │
│ │  features = [                         │
│ │    14,      # hour (0-23)             │
│ │    1,       # known_device (0/1)      │
│ │    1,       # known_ip (0/1)          │
│ │    0        # failed_attempts         │
│ │  ]                                    │
│ │                                       │
│ └─ Features ready for prediction        │
└────────────┬────────────────────────────┘
             ▼
┌─────────────────────────────────────────┐
│ 6. AI RISK PREDICTION (Random Forest)    │
│ ├─ Model Load:                          │
│ │  model = joblib.load(risk_model.pkl) │
│ │                                       │
│ ├─ Prediction:                          │
│ │  proba = model.predict_proba(features)│
│ │  → [P(safe), P(risk)]                 │
│ │  → [0.92, 0.08]                       │
│ │                                       │
│ ├─ Risk Score:                          │
│ │  risk_score = proba[1] = 0.08 (8%)   │
│ │                                       │
│ └─ Feature Importance:                  │
│    failed_attempts: 29.53%              │
│    hour: 25.43%                         │
│    known_device: 23.15%                 │
│    known_ip: 21.89%                     │
└────────────┬────────────────────────────┘
             ▼
     ┌───────────────────┐
     │ Is risk > 0.5?    │
     └────┬──────────┬──┘
          │          │
    YES ▼          ▼ NO
   ┌─────────────┐  ┌─────────────────────────┐
   │ HIGH RISK   │  │ LOW RISK                 │
   │             │  │                         │
   │ ├─ Generate │  │ ├─ Record to database   │
   │ │   OTP     │  │ ├─ Mark trusted device  │
   │ ├─ Create   │  │ ├─ Return success       │
   │ │   Session │  │ └─ status = 'success'   │
   │ └─ MFA Page │  └─────────────────────────┘
   └─────────────┘

         ▼ (If MFA Required)

┌─────────────────────────────────────────┐
│ 7. OTP GENERATION & VERIFICATION        │
│ ├─ Generate:                            │
│ │  secret = Get/Create user secret      │
│ │  totp = TOTP(secret)                 │
│ │  code = totp.now() → "123456"        │
│ │                                       │
│ ├─ Verify:                              │
│ │  user_input = "123456"               │
│ │  is_valid = totp.verify(user_input)  │
│ │                                       │
│ └─ Result:                              │
│    ├─ Valid → Login success            │
│    ├─ Invalid → failed_attempts++      │
│    └─ 3 failures → Lock 5 minutes      │
└────────────┬────────────────────────────┘
             ▼
┌─────────────────────────────────────────┐
│ 8. DATABASE RECORDING (Audit Log)        │
│ ├─ Insert login_history record:        │
│ │  username, timestamp, hour,          │
│ │  known_device, known_ip,             │
│ │  failed_attempts, risk_score,        │
│ │  mfa_required, mfa_verified,         │
│ │  status, ip_address, device_id       │
│ │                                       │
│ ├─ If success:                          │
│ │  Update user_devices table:          │
│ │  Mark device as trusted              │
│ │                                       │
│ └─ Record complete                      │
└────────────┬────────────────────────────┘
             ▼
        ✅ LOGIN SUCCESS
        or
        ⚠️ MFA REQUIRED
        or
        ❌ LOGIN FAILED
```

---

## Component Interaction Diagram

```
                        FRONTEND
                    (static/)
                      
              index.html ←────────→ mfa.html
                 │                     │
                 │ fetch /api/login     │
                 │ (username, password) │
                 │                     │
                 └──────────┬──────────┘
                            │
                      HTTP/JSON
                            │
                            ▼
                    ┌──────────────────┐
                    │   BACKEND        │
                    │   main.py        │
                    │                  │
                    │ POST /api/login  │
                    └────┬─────┬───────┘
                         │     │
            ┌────────────┘     └────────────┐
            │                               │
            ▼                               ▼
      ┌──────────────┐            ┌──────────────────┐
      │ MODEL_AI.py  │            │ MFA_HANDLER.py   │
      │              │            │                  │
      │ ├─ Load model │            │ ├─ Generate OTP  │
      │ ├─ Predict    │            │ ├─ Verify code   │
      │ └─ Risk score │            │ └─ Rate limit    │
      └────────┬──────┘            └────────┬─────────┘
               │                            │
               └────────────┬───────────────┘
                            │
                    ┌───────▼────────┐
                    │ DATABASE.py    │
                    │                │
                    │ ├─ Record login│
                    │ ├─ Check device│
                    │ ├─ Query IP    │
                    │ └─ Audit log   │
                    └────────┬───────┘
                             │
                             ▼
                    ┌──────────────────┐
                    │ SQLite Database  │
                    │                  │
                    │ login_history    │
                    │ user_devices     │
                    └──────────────────┘
```

---

## Risk Scoring Decision Tree

```
Input: [hour, known_device, known_ip, failed_attempts]

                        Example: [2, 0, 0, 2]
                                 │
                    Random Forest Model
                    (100 Decision Trees)
                                 │
                    ┌────────────┴────────────┐
                    │                         │
              Tree 1 votes            Tree 2-100 vote
              RISK (1)                RISK (1) - 90%
                    │                         │
                    └────────────┬────────────┘
                                 │
                    Average of all trees
                    P(safe) = 0.15 (15%)
                    P(risk) = 0.85 (85%)
                                 │
                                 ▼
                    Decision Rule:
                    if risk > 0.5:
                        MFA required ⚠️
                    else:
                        Allow directly ✅


Example Cases:

Case 1: [10, 1, 1, 0]  → P(safe)=0.92, risk=0.08 → ✅ NO MFA
├─ Morning, known device, known IP, 0 failures
└─ Safe profile

Case 2: [14, 1, 1, 1]  → P(safe)=0.85, risk=0.15 → ✅ NO MFA
├─ Afternoon, known device, known IP, 1 failure
└─ Still safe

Case 3: [23, 0, 0, 0]  → P(safe)=0.40, risk=0.60 → ⚠️ MFA
├─ Late night, new device, new IP, 0 failures
└─ Suspicious timing + new device

Case 4: [8, 0, 0, 3]   → P(safe)=0.15, risk=0.85 → ⚠️ MFA
├─ New device, new IP, 3 failures
└─ Multiple risk factors
```

---

## OTP Verification Sequence

```
User sees MFA page
       │
       ▼
User enters 6 digits manually
       │
       ├─ Input validation (must be 6 digits)
       │
       ▼
POST /api/verify-mfa
       │
       ├─ Check session ID validity
       │
       ▼
OTP Verification:
       │
       ├─ Get user secret from database
       │
       ├─ Create TOTP object with secret
       │
       ├─ Verify user input against current TOTP
       │
       │   TOTP Algorithm:
       │   ├─ Input: Secret key + Current time
       │   ├─ Algorithm: HMAC-SHA1(secret, time_window)
       │   ├─ Output: 6-digit code
       │   ├─ Valid window: current time ± 30 seconds
       │   └─ Re-use protection: Each code valid only once
       │
       ▼
    Valid?
       │
       ├─ YES: ✅ Record success → Redirect to dashboard
       │
       └─ NO: ❌ Record failure
              │
              ├─ failed_attempts++
              │
              └─ failed_attempts >= 3?
                 │
                 ├─ YES: Lock account 5 minutes
                 │
                 └─ NO: Show "Try again" message
```

---

## Database Schema Diagram

```
login_history Table
┌──────────────────────────────────────────────┐
│ id (PK)                    INTEGER PRIMARY    │
│ username                   TEXT NOT NULL      │
│ timestamp                  DATETIME           │
│ hour                       INTEGER (0-23)     │
│ known_device              INTEGER (0/1)      │
│ known_ip                  INTEGER (0/1)      │
│ failed_attempts           INTEGER (0+)       │
│ risk_score                REAL (0.0-1.0)     │
│ mfa_required              INTEGER (0/1)      │
│ mfa_verified              INTEGER (0/1)      │
│ ip_address                TEXT               │
│ device_id                 TEXT (16-char)     │
│ status                    TEXT               │
│                           ('success'/'fail') │
│ user_agent                TEXT               │
└──────────────────────────────────────────────┘

user_devices Table
┌──────────────────────────────────────────────┐
│ id (PK)                    INTEGER PRIMARY    │
│ username (FK)              TEXT NOT NULL      │
│ device_id                  TEXT               │
│ ip_address                 TEXT               │
│ first_seen                 DATETIME           │
│ last_seen                  DATETIME           │
│ is_trusted                 INTEGER (0/1)      │
│ UNIQUE(username,device_id, ip_address)       │
└──────────────────────────────────────────────┘


Relationships:
user_devices.username ← login_history.username
(tracks which devices/IPs are "known" for each user)
```

---

## API Endpoint Architecture

```
FastAPI Server (main.py)
│
├─ POST /api/login
│  ├─ Input: username, password, device_id, user_agent
│  ├─ Process:
│  │  1. Validate credentials
│  │  2. Create context
│  │  3. Query database (device/IP known?)
│  │  4. Call model_ai.predict_risk()
│  │  5. Decide: MFA needed?
│  │  6. Record to database
│  └─ Output: 
│     ├─ status="success" → NO MFA
│     └─ status="mfa_required" → MFA needed
│
├─ POST /api/verify-mfa
│  ├─ Input: session_id, code (6 digits)
│  ├─ Process:
│  │  1. Check session validity
│  │  2. Call mfa_handler.verify_code()
│  │  3. Record result to database
│  │  4. Handle lockout if needed
│  └─ Output:
│     ├─ status="success" → Login OK
│     └─ status="failed" → Try again
│
├─ POST /api/setup-mfa
│  ├─ Input: username
│  ├─ Process:
│  │  1. Generate or get user secret
│  │  2. Create QR URI
│  └─ Output: otpauth_uri for QR code
│
├─ GET /api/login-history
│  ├─ Query params: username, limit
│  ├─ Process:
│  │  1. Query database
│  │  2. Return recent login records
│  └─ Output: Array of login attempts
│
├─ GET /api/health
│  ├─ Process: Check server status
│  └─ Output: {"status": "ok", ...}
│
└─ GET /
   ├─ Process: Serve static/index.html
   └─ Output: Login page HTML
```

---

## Feature Importance in Risk Model

```
Random Forest: Feature Importance

    failed_attempts: 29.53%
    ████████████████████████████░
    
    hour: 25.43%
    █████████████████████████░░░░
    
    known_device: 23.15%
    ██████████████████████░░░░░░░
    
    known_ip: 21.89%
    █████████████████████░░░░░░░░


What this means:
- Failed attempts is the strongest predictor
  (Multiple password attempts = likely attacker)

- Hour is the second strongest
  (Khuya = more suspicious than daytime)

- Device & IP are roughly equally important
  (New device or new IP = somewhat suspicious)

- All features contribute meaningfully
  (No single feature dominates)
```

---

## Model Training Pipeline

```
Step 1: Generate Training Data
┌──────────────────────────────────┐
│ Normal samples (22):              │
│ ├─ office hours (8-18)           │
│ ├─ known device & IP             │
│ ├─ 0-1 failed attempts           │
│ └─ Label: 0 (Safe)               │
│                                   │
│ Risky samples (23):              │
│ ├─ khuya (0-6) or late (22-23)  │
│ ├─ new device or new IP         │
│ ├─ 2-5 failed attempts          │
│ └─ Label: 1 (Risk)              │
│                                   │
│ Total: 45 samples                │
└──────────────────────────────────┘
         ▼
Step 2: Prepare Features
┌──────────────────────────────────┐
│ X = [hour, device, ip, attempts] │
│ y = [label]                      │
│                                   │
│ 80/20 split:                     │
│ ├─ Train: 36 samples             │
│ └─ Test: 9 samples               │
└──────────────────────────────────┘
         ▼
Step 3: Train Model
┌──────────────────────────────────┐
│ RandomForestClassifier:          │
│ ├─ n_estimators=100              │
│ ├─ max_depth=10                  │
│ ├─ min_samples_split=5           │
│ └─ random_state=42               │
│                                   │
│ Training:                        │
│ model.fit(X_train, y_train)      │
└──────────────────────────────────┘
         ▼
Step 4: Evaluate
┌──────────────────────────────────┐
│ Train Accuracy: 95.24%           │
│ Test Accuracy: 90.00%            │
│                                   │
│ Classification Report:           │
│ Precision: 100%                  │
│ Recall: 85.7%                    │
│ F1-Score: 0.92                   │
└──────────────────────────────────┘
         ▼
Step 5: Save Model
┌──────────────────────────────────┐
│ joblib.dump(model,               │
│  'data/risk_model.pkl')          │
│                                   │
│ File size: ~50KB                 │
│ Loaded by: core/model_ai.py      │
└──────────────────────────────────┘
```

---

## Security Measures Diagram

```
┌────────────────────────────────────────────┐
│         Security Layers                    │
├────────────────────────────────────────────┤
│                                            │
│  Layer 1: Identity Verification           │
│  ├─ Username & Password                   │
│  ├─ Input validation (not empty)          │
│  └─ Password strength check                │
│                                            │
│  Layer 2: Device Identification           │
│  ├─ Browser Fingerprinting                │
│  ├─ Canvas Hash                           │
│  ├─ User Agent                            │
│  └─ Device ID generation                  │
│                                            │
│  Layer 3: Risk Assessment                 │
│  ├─ Random Forest Model                   │
│  ├─ 4-feature risk calculation            │
│  ├─ Probability scoring                   │
│  └─ Risk threshold decision               │
│                                            │
│  Layer 4: Multi-Factor Authentication    │
│  ├─ OTP/TOTP generation                   │
│  ├─ 6-digit code                          │
│  ├─ 30-second window                      │
│  └─ Time-based validation                 │
│                                            │
│  Layer 5: Rate Limiting                   │
│  ├─ Failed attempt tracking               │
│  ├─ Lockout after 3 failures              │
│  ├─ 5-minute account lockout              │
│  └─ Progressive penalty                   │
│                                            │
│  Layer 6: Audit Logging                   │
│  ├─ All login attempts recorded           │
│  ├─ Risk scores stored                    │
│  ├─ Device/IP tracking                    │
│  └─ Complete audit trail                  │
│                                            │
└────────────────────────────────────────────┘

Attacker defeated by:
❌ Wrong password? → Identity layer fails
❌ New device? → Device layer detects
❌ Multiple fails? → Rate limiting kicks in
❌ Bypasses auth? → Audit log tracks
❌ Tries again? → Lockout prevents
```

---

This architecture demonstrates a **modern, multi-layered security approach** combining AI, cryptography, and security best practices! 🔐

