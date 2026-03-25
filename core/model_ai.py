import joblib
import os
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class RiskScorer:
    """
    Dự đoán rủi ro đăng nhập bằng Random Forest
    Input features: [hour, known_device, known_ip, failed_attempts]
    Output: risk_probability (0-1)
    """
    
    def __init__(self, model_path='data/risk_model.pkl'):
        self.model_path = model_path
        self.model = None
        self.load_model()
    
    def load_model(self):
        """Load model từ file .pkl"""
        if not os.path.exists(self.model_path):
            logger.warning(f"Model file not found at {self.model_path}")
            logger.warning("Hãy chạy: python data/train_model.py để tạo model")
            raise FileNotFoundError(f"Model không tồn tại: {self.model_path}")
        
        self.model = joblib.load(self.model_path)
        logger.info("✓ Model loaded successfully")
    
    def predict_risk(self, context: dict) -> float:
        """
        Dự đoán rủi ro từ context đăng nhập
        
        Args:
            context: {
                'hour': int (0-23),
                'known_device': int (1/0),
                'device_type': int encoded,
                'location': int encoded
            }
        
        Returns:
            float: Xác suất rủi ro (0-1)
        """
        try:
            # Extract features theo đúng thứ tự huấn luyện: hour, known_device, device_type, location
            features = [
                int(context.get('hour', datetime.now().hour)),
                int(context.get('known_device', 0)),
                int(context.get('device_type', 0)),
                int(context.get('location', 0))
            ]
            
            # Dự đoán xác suất cho mỗi class [P(safe), P(risk)]
            probabilities = self.model.predict_proba([features])[0]
            
            # Trả về xác suất rủi ro (class 1)
            risk_probability = probabilities[1]
            
            logger.info(f"Risk prediction - Features: {features}, Risk: {risk_probability:.2%}")
            return risk_probability
        
        except Exception as e:
            logger.error(f"Error predicting risk: {e}")
            # Fallback: nếu lỗi, cho rủi ro cao (safety first)
            return 0.7

def predict_risk(context: dict) -> float:
    """Helper function - dự đoán rủi ro"""
    scorer = RiskScorer()
    return scorer.predict_risk(context)
