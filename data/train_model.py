import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix
import joblib
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def load_training_data_from_csv(csv_path: str = 'data/ZeroTrust_Encoded_Data.csv') -> pd.DataFrame:
    """
    Load encoded CSV and prepare training DataFrame.

    Expected CSV columns (encoded):
      - Timestamp (hour 0-23)
      - Device_Type (int code)
      - Location (int code)
      - Is_Known_Device (1/0)
      - Target_Class (label: 0 safe, 1 risk)

    We use features: [hour, Is_Known_Device, Device_Type, Location]
    """
    logger.info(f"Loading training data from {csv_path}...")
    df = pd.read_csv(csv_path)

    # Validate required columns
    expected = {'Timestamp', 'Device_Type', 'Location', 'Is_Known_Device', 'Target_Class'}
    if not expected.issubset(set(df.columns)):
        missing = expected - set(df.columns)
        raise ValueError(f"CSV missing required columns: {missing}")

    # Rename and select columns
    df = df.rename(columns={'Timestamp': 'hour', 'Is_Known_Device': 'known_device', 'Target_Class': 'label'})

    # Ensure numeric types
    df['hour'] = pd.to_numeric(df['hour'], errors='coerce').fillna(0).astype(int)
    df['known_device'] = pd.to_numeric(df['known_device'], errors='coerce').fillna(0).astype(int)
    df['Device_Type'] = pd.to_numeric(df['Device_Type'], errors='coerce').fillna(0).astype(int)
    df['Location'] = pd.to_numeric(df['Location'], errors='coerce').fillna(0).astype(int)
    df['label'] = pd.to_numeric(df['label'], errors='coerce').fillna(0).astype(int)

    logger.info(f"Loaded {len(df)} rows from CSV")
    return df

def train_model(df: pd.DataFrame, model_path: str = 'data/risk_model.pkl'):
    """
    Huấn luyện Random Forest model
    
    Args:
        df: DataFrame với features và label
        model_path: Đường dẫn lưu model
    """
    
    # Tách features và label
    X = df.drop('label', axis=1)
    y = df['label']
    
    logger.info("Features used for training:")
    for i, col in enumerate(X.columns):
        logger.info(f"  [{i}] {col}")
    
    # Chia dữ liệu (80% train, 20% test)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    
    logger.info(f"Data split: {len(X_train)} train, {len(X_test)} test")
    
    # Huấn luyện model
    model = RandomForestClassifier(
        n_estimators=100,      # Số cây quyết định
        max_depth=10,          # Độ sâu tối đa
        min_samples_split=5,   # Số sample tối thiểu để split
        random_state=42,
        n_jobs=-1              # Dùng tất cả CPU cores
    )
    
    logger.info("Training Random Forest model...")
    model.fit(X_train, y_train)
    
    # Đánh giá
    train_score = model.score(X_train, y_train)
    test_score = model.score(X_test, y_test)
    
    logger.info(f"✓ Model trained successfully!")
    logger.info(f"  - Training accuracy: {train_score:.2%}")
    logger.info(f"  - Test accuracy: {test_score:.2%}")
    
    # Classification report
    y_pred = model.predict(X_test)
    cls_report = classification_report(y_test, y_pred, 
                                      target_names=['Safe', 'Risk'], output_dict=True)
    logger.info("\nClassification Report:")
    logger.info(classification_report(y_test, y_pred, target_names=['Safe', 'Risk']))
    
    # Feature importance
    logger.info("\nFeature Importance:")
    importances = model.feature_importances_
    for feature, importance in zip(X.columns, importances):
        logger.info(f"  - {feature}: {importance:.2%}")
    
    # Lưu model
    Path(model_path).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_path)
    logger.info(f"✓ Model saved to {model_path}")
    
    # Save metrics for UI
    metrics = {
        'train_accuracy': train_score,
        'test_accuracy': test_score,
        'error_rate': 1.0 - test_score,
        'classification_report': cls_report,
        'feature_importance': {feature: float(importance) for feature, importance in zip(X.columns, importances)}
    }
    try:
        import json
        with open('data/model_metrics.json', 'w') as mf:
            json.dump(metrics, mf, indent=2)
        logger.info("✓ Metrics saved to data/model_metrics.json")
    except Exception as e:
        logger.error(f"Error saving metrics: {e}")
    
    return model, metrics

def test_model(model, test_cases: list):
    """
    Test model với các case cụ thể
    
    Args:
        model: Trained RandomForest model
        test_cases: Danh sách các test case
    """
    logger.info("\n" + "="*60)
    logger.info("Testing Model with Specific Cases")
    logger.info("="*60)
    
    for i, case in enumerate(test_cases, 1):
        hour, known_device, device_type, location = case
        
        # Dự đoán
        prediction = model.predict([[hour, known_device, device_type, location]])[0]
        probabilities = model.predict_proba([[hour, known_device, device_type, location]])[0]
        
        risk_prob = probabilities[1]  # Xác suất rủi ro
        
        logger.info(f"\nTest {i}:")
        logger.info(f"  Hour: {hour:2d}, Known Device: {known_device}, Device Type: {device_type}, Location: {location}")
        logger.info(f"  Prediction: {'RISK ⚠️' if prediction == 1 else 'SAFE ✓'} (Risk probability: {risk_prob:.1%})")
        logger.info(f"  Safe: {probabilities[0]:.1%} | Risk: {risk_prob:.1%}")

if __name__ == "__main__":
    # 1. Load data from provided encoded CSV
    csv_path = 'data/ZeroTrust_Encoded_Data.csv'
    df = load_training_data_from_csv(csv_path)

    # 2. Huấn luyện model
    model, metrics = train_model(df)

    # 3. Test model with representative cases (hour, known_device, device_type, location)
    test_cases = [
        [10, 1, 1, 6],   # Typical work hour, known device
        [14, 1, 2, 2],   # Afternoon, known device
        [2, 0, 0, 0],    # Early morning, unknown device/location (risk)
        [8, 0, 1, 3],    # Unknown device but common device type
        [23, 0, 0, 1],   # Late night unknowns
    ]

    test_model(model, test_cases)

    logger.info("\n" + "="*60)
    logger.info("Training complete! Model ready for use.")
    logger.info(f"Train accuracy: {metrics['train_accuracy']:.2%}")
    logger.info(f"Test accuracy: {metrics['test_accuracy']:.2%}")
    logger.info("Model saved to data/risk_model.pkl")
    logger.info("="*60)
