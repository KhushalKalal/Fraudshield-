# app/api/advanced_predict.py
from fastapi import APIRouter, HTTPException, BackgroundTasks
from app.models.transaction import Transaction, TransactionResponse
from app.models.model_loader import model_manager
from app.services.database import DatabaseService
from datetime import datetime
import numpy as np
import logging

router = APIRouter(prefix="/advanced", tags=["advanced"])
logger = logging.getLogger(__name__)
db = DatabaseService()

def transaction_to_features_15(transaction: Transaction) -> np.ndarray:
    """
    Convert transaction to 15 features for Random Forest
    """
    amount = transaction.amount
    hour = transaction.timestamp.hour if hasattr(transaction.timestamp, 'hour') else 12
    day_of_week = transaction.timestamp.weekday() if hasattr(transaction.timestamp, 'weekday') else 0
    is_weekend = 1 if day_of_week >= 5 else 0
    log_amount = np.log1p(amount)
    amount_rounded = 1 if amount % 1 == 0 else 0
    
    # Use merchant_city for country risk (since merchant_country may not exist)
    high_risk_countries = ['NG', 'RU', 'UA', 'RO', 'PK', 'BD', 'Dubai', 'Singapore', 'Lagos']
    merchant_location = transaction.merchant_city if hasattr(transaction, 'merchant_city') else ''
    high_risk_country = 1 if any(risk in merchant_location for risk in high_risk_countries) else 0
    
    transaction_velocity_1h = 1
    transaction_velocity_24h = 5
    avg_amount_30d = amount
    distance_from_home = 0
    new_location = 0
    new_card = 0
    new_upi = 0
    unusual_time = 1 if hour < 6 or hour > 23 else 0
    
    return np.array([
        amount, hour, day_of_week, is_weekend,
        log_amount, amount_rounded, high_risk_country,
        transaction_velocity_1h, transaction_velocity_24h,
        avg_amount_30d, distance_from_home, new_location,
        new_card, new_upi, unusual_time
    ])

def transaction_to_features_29(transaction: Transaction) -> np.ndarray:
    """
    Convert transaction to 29 features for PyTorch
    """
    amount = transaction.amount
    hour = transaction.timestamp.hour if hasattr(transaction.timestamp, 'hour') else 12
    
    features = []
    for i in range(28):
        value = np.sin(amount * (i+1) / 10000) * np.cos(hour * (i+1) / 12)
        # Add some variation based on merchant name
        merchant_value = len(transaction.merchant_name) if hasattr(transaction, 'merchant_name') else 0
        value += np.sin(merchant_value * (i+1) / 100) * 0.1
        features.append(float(value))
    
    amount_scaled = np.log1p(amount) / 10
    features.append(amount_scaled)
    
    return np.array(features)

@router.post("/predict", response_model=TransactionResponse)
async def advanced_predict(transaction: Transaction, background_tasks: BackgroundTasks):
    """
    Predict fraud using ensemble of PyTorch + Random Forest
    """
    try:
        logger.info(f"🤖 Advanced prediction for: {transaction.transaction_id}")
        
        # Get predictions from both models separately
        predictions = {}
        
        # PyTorch prediction (29 features)
        prob_pt = 0.5
        if 'pytorch_2023' in model_manager.models:
            try:
                features_29 = transaction_to_features_29(transaction)
                prob_pt = model_manager.predict_pytorch(features_29)
                predictions['pytorch_2023'] = prob_pt
                logger.info(f"PyTorch prediction: {prob_pt:.4f}")
            except Exception as e:
                logger.error(f"PyTorch prediction failed: {e}")
        else:
            predictions['pytorch_2023'] = 0.5
            logger.warning("PyTorch model not available")
        
        # Random Forest prediction (15 features)
        prob_rf = 0.5
        if 'random_forest' in model_manager.models:
            try:
                features_15 = transaction_to_features_15(transaction)
                prob_rf = model_manager.predict_rf(features_15)
                predictions['random_forest'] = prob_rf
                logger.info(f"Random Forest prediction: {prob_rf:.4f}")
            except Exception as e:
                logger.error(f"Random Forest prediction failed: {e}")
        else:
            predictions['random_forest'] = 0.5
            logger.warning("Random Forest model not available")
        
        # Ensemble (60% PyTorch, 40% Random Forest)
        final_prob = (prob_pt * 0.6) + (prob_rf * 0.4)
        
        # Determine risk level
        if final_prob < 0.3:
            risk_level = 'LOW'
            is_fraud = False
        elif final_prob < 0.5:
            risk_level = 'MEDIUM'
            is_fraud = False
        elif final_prob < 0.7:
            risk_level = 'HIGH'
            is_fraud = True
        else:
            risk_level = 'CRITICAL'
            is_fraud = True
        
        # Create response
        response = TransactionResponse(
            transaction_id=transaction.transaction_id,
            is_fraud=is_fraud,
            fraud_probability=final_prob,
            risk_level=risk_level,
            explanation=f"PyTorch: {prob_pt:.2%}, RF: {prob_rf:.2%}",
            timestamp=datetime.now()
        )
        
        # Save to database
        background_tasks.add_task(
            db.save_transaction,
            transaction.dict(),
            response.dict(),
            []
        )
        
        logger.info(f"✅ Prediction: {risk_level} risk ({final_prob:.2%})")
        return response
        
    except Exception as e:
        logger.error(f"Error in advanced prediction: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/models")
async def list_models():
    """List all loaded models"""
    return {
        "loaded_models": list(model_manager.models.keys()),
        "device": str(model_manager.device),
        "ensemble_config": "PyTorch (60%) + Random Forest (40%)",
        "note": "PyTorch uses 29 features, Random Forest uses 15 features"
    }

@router.get("/test")
async def test_prediction():
    """Test prediction with sample data"""
    from datetime import datetime
    
    # Create a sample transaction object
    class SampleTransaction:
        def __init__(self):
            self.transaction_id = "TEST_001"
            self.amount = 45000.0
            self.timestamp = datetime.now()
            self.payment_method = "UPI"
            self.user_id = "USER_TEST_002"
            self.card_last_four = "4242"
            self.ip_address = "203.45.67.89"
            self.merchant_name = "Suspicious Store"
            self.merchant_city = "Dubai"
            self.merchant_state = "Dubai"
            self.currency = "USD"
    
    sample = SampleTransaction()
    
    # Get predictions
    features_15 = transaction_to_features_15(sample)
    features_29 = transaction_to_features_29(sample)
    
    prob_rf = model_manager.predict_rf(features_15) if 'random_forest' in model_manager.models else 0.5
    prob_pt = model_manager.predict_pytorch(features_29) if 'pytorch_2023' in model_manager.models else 0.5
    
    return {
        "random_forest": {
            "features_used": 15,
            "probability": prob_rf,
            "features_sample": [round(x, 4) for x in features_15[:5].tolist()]
        },
        "pytorch": {
            "features_used": 29,
            "probability": prob_pt,
            "features_sample": [round(x, 4) for x in features_29[:5].tolist()]
        },
        "ensemble": {
            "probability": round((prob_pt * 0.6) + (prob_rf * 0.4), 4),
            "weights": "PyTorch 60%, Random Forest 40%"
        }
    }