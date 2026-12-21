# app/api/ml_endpoints.py
from fastapi import APIRouter, HTTPException, BackgroundTasks
from app.models.transaction import Transaction, TransactionResponse
from app.models.ml_model import FraudMLModel
from app.services.database import DatabaseService
from app.services.alert_service import alert_service
from datetime import datetime
import logging
import os

router = APIRouter(prefix="/ml", tags=["ml"])
logger = logging.getLogger(__name__)

# Initialize services
db = DatabaseService()
model = FraudMLModel()

# Try to load existing model
model_path = 'models/fraud_ml_model.pkl'
if os.path.exists(model_path):
    model.load_model(model_path)
    logger.info("✅ ML Model loaded successfully")
else:
    logger.warning("⚠️ No trained model found. Please train the model first.")

@router.post("/predict", response_model=TransactionResponse)
async def ml_predict(transaction: Transaction, background_tasks: BackgroundTasks):
    """
    Predict fraud using Machine Learning model and send alerts if needed
    """
    try:
        logger.info(f"🤖 ML analyzing transaction: {transaction.transaction_id}")
        
        # Get user history for context
        user_history = get_user_history(transaction.user_id)
        
        # Get ML prediction
        ml_result = model.predict(transaction.dict(), user_history)
        
        # Create response
        response = TransactionResponse(
            transaction_id=transaction.transaction_id,
            is_fraud=ml_result['is_fraud'],
            fraud_probability=ml_result['probability'],
            risk_level=ml_result['risk_level'],
            explanation=ml_result['explanation'],
            timestamp=datetime.now()
        )
        
        # Save to database
        background_tasks.add_task(
            db.save_transaction,
            transaction.dict(),
            response.dict(),
            [f['feature'] for f in ml_result.get('top_factors', [])]
        )
        
        # ========== STEP 3: ADD ALERT TRIGGER HERE ==========
        # Send alert if fraud detected or high risk
        if ml_result['is_fraud'] or ml_result['risk_level'] in ['HIGH', 'CRITICAL']:
            # Get user details
            user = db.get_user(transaction.user_id)
            
            if user and user.get('email'):
                # Send fraud alert email in background
                background_tasks.add_task(
                    alert_service.send_fraud_alert,
                    user['email'],  # recipient email
                    transaction.dict(),  # transaction details
                    ml_result  # risk assessment
                )
                logger.info(f"📧 Fraud alert queued for {user['email']}")
                
                # Also create in-app alert
                alert_msg = f"🚨 Fraud detected! ₹{transaction.amount} at {transaction.merchant_name}"
                background_tasks.add_task(
                    db.create_alert,
                    transaction.user_id,
                    transaction.transaction_id,
                    "ML_FRAUD_ALERT",
                    alert_msg
                )
            else:
                logger.warning(f"⚠️ No email found for user {transaction.user_id}")
        
        # ========== ADD DAILY SUMMARY CHECK ==========
        # Check if we should send daily summary (you can schedule this separately)
        # This is just for demonstration - in production, use a scheduler
        
        logger.info(f"✅ ML analysis complete: {response.risk_level} risk")
        return response
        
    except Exception as e:
        logger.error(f"❌ Error in ML prediction: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/model/info")
async def get_model_info():
    """Get information about the ML model"""
    return {
        "model_type": "Random Forest",
        "version": model.model_version,
        "trained": model.trained,
        "training_date": model.training_date,
        "performance": model.performance_metrics,
        "top_features": dict(list(model.feature_importance.items())[:5]) if model.feature_importance else {}
    }

@router.post("/model/retrain")
async def retrain_model(background_tasks: BackgroundTasks):
    """Retrain the ML model with new data"""
    
    def train_task():
        logger.info("🔄 Starting model retraining...")
        df = model.generate_training_data(30000)
        metrics = model.train(df)
        model.save_model()
        logger.info(f"✅ Model retrained. New accuracy: {metrics['accuracy']:.3f}")
    
    background_tasks.add_task(train_task)
    
    return {
        "message": "Model retraining started",
        "status": "Training in background"
    }

# ========== NEW: Test Alert Endpoint ==========
@router.post("/test-alert")
async def test_alert(user_id: str, background_tasks: BackgroundTasks):
    """Test the alert system manually"""
    try:
        # Get user
        user = db.get_user(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Create test transaction
        test_transaction = {
            'transaction_id': f"TEST_ALERT_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            'amount': 50000,
            'merchant_name': 'Test Merchant',
            'merchant_city': 'Mumbai',
            'merchant_state': 'Maharashtra',
            'payment_method': 'UPI',
            'user_id': user_id
        }
        
        # Test risk data
        test_risk = {
            'risk_level': 'HIGH',
            'probability': 0.85,
            'explanation': 'Test alert - suspicious transaction detected',
            'top_factors': [
                {'feature': 'amount', 'importance': 0.3},
                {'feature': 'location', 'importance': 0.25}
            ]
        }
        
        # Send test alert
        background_tasks.add_task(
            alert_service.send_fraud_alert,
            user['email'],
            test_transaction,
            test_risk
        )
        
        return {
            "success": True,
            "message": f"Test alert sent to {user['email']}",
            "user": user['email']
        }
        
    except Exception as e:
        logger.error(f"Error sending test alert: {e}")
        raise HTTPException(status_code=500, detail=str(e))

def get_user_history(user_id: str) -> dict:
    """Get user transaction history for context"""
    try:
        transactions = db.get_user_transactions(user_id, days=30)
        
        if not transactions:
            return {
                'txn_count_1h': 1,
                'txn_count_24h': 5,
                'avg_amount': 1000
            }
        
        # Calculate statistics
        amounts = [t['amount'] for t in transactions]
        now = datetime.now()
        
        # Transactions in last hour
        txn_1h = len([t for t in transactions 
                     if (now - datetime.fromisoformat(t['timestamp'])).total_seconds() < 3600])
        
        return {
            'txn_count_1h': max(txn_1h, 1),
            'txn_count_24h': len(transactions),
            'avg_amount': sum(amounts) / len(amounts) if amounts else 1000
        }
    except Exception as e:
        logger.error(f"Error getting user history: {e}")
        return {
            'txn_count_1h': 1,
            'txn_count_24h': 5,
            'avg_amount': 1000
        }