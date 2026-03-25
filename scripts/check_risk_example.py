import sys, os
# add project root to path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, project_root)

from core.model_ai import RiskScorer
from main import encode_category

scorer = RiskScorer(model_path='data/risk_model_50k.pkl')
code = encode_category('Macbook_Air_M2','Device_Type')
print('device code', code)
risk = scorer.predict_risk({'hour':14,'known_device':1,'device_type':code,'location':0})
print('risk score', risk)
