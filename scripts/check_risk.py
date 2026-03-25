import sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from main import encode_category, risk_scorer

ctx = {
    'hour': 3,
    'known_device': 0,
    'device_type': encode_category('Linux_Server', 'Device_Type'),
    'location': encode_category('Unknown_Proxy', 'Location')
}
print('encoded context', ctx)
risk = risk_scorer.predict_risk(ctx)
print('risk score', risk)
