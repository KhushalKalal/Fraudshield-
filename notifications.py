# app/api/notifications.py
from fastapi import APIRouter, HTTPException, BackgroundTasks
from app.services.alert_service import alert_service
from app.services.database import DatabaseService
from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime
import logging

router = APIRouter(prefix="/notifications", tags=["notifications"])
logger = logging.getLogger(__name__)
db = DatabaseService()

class EmailAlertRequest(BaseModel):
    user_id: str
    email: EmailStr
    alert_type: str  # 'fraud', 'login', 'summary'
    transaction_id: Optional[str] = None

class NotificationSettings(BaseModel):
    user_id: str
    email_alerts: bool = True
    sms_alerts: bool = False
    push_alerts: bool = True
    daily_summary: bool = True
    fraud_alerts: bool = True
    login_alerts: bool = True
    min_amount_alert: float = 10000

@router.post("/test-email")
async def test_email(email: str):
    """Send test email"""
    try:
        test_transaction = {
            'transaction_id': 'TXN_TEST_001',
            'amount': 25000,
            'merchant_name': 'Test Merchant',
            'merchant_city': 'Mumbai',
            'merchant_state': 'Maharashtra',
            'payment_method': 'UPI'
        }
        
        test_risk = {
            'risk_level': 'HIGH',
            'explanation': 'Unusual location, high amount'
        }
        
        await alert_service.send_fraud_alert(email, test_transaction, test_risk)
        
        return {
            'success': True,
            'message': f'Test email sent to {email}'
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/settings/{user_id}")
async def update_notification_settings(user_id: str, settings: NotificationSettings):
    """Update user notification preferences"""
    try:
        # Store in database (you'll need to add this to your DB service)
        logger.info(f"Updating settings for {user_id}: {settings}")
        
        return {
            'success': True,
            'message': 'Notification settings updated',
            'settings': settings
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/settings/{user_id}")
async def get_notification_settings(user_id: str):
    """Get user notification preferences"""
    try:
        # Default settings
        settings = {
            'email_alerts': True,
            'sms_alerts': False,
            'push_alerts': True,
            'daily_summary': True,
            'fraud_alerts': True,
            'login_alerts': True,
            'min_amount_alert': 10000
        }
        
        return settings
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/send-fraud-alert")
async def send_fraud_alert(request: EmailAlertRequest, background_tasks: BackgroundTasks):
    """Send fraud alert email"""
    try:
        # Get transaction details
        transaction = db.get_transaction(request.transaction_id) if request.transaction_id else {
            'transaction_id': 'UNKNOWN',
            'amount': 0,
            'merchant_name': 'Unknown',
            'merchant_city': 'Unknown'
        }
        
        risk_data = {
            'risk_level': 'HIGH',
            'explanation': 'Suspicious transaction detected'
        }
        
        # Send in background
        background_tasks.add_task(
            alert_service.send_fraud_alert,
            request.email,
            transaction,
            risk_data
        )
        
        return {
            'success': True,
            'message': 'Fraud alert queued for sending'
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/send-daily-summary/{user_id}")
async def send_daily_summary(user_id: str, background_tasks: BackgroundTasks):
    """Send daily transaction summary"""
    try:
        # Get user email
        user = db.get_user(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Get today's stats
        transactions = db.get_user_transactions(user_id, days=1)
        
        today_txns = [t for t in transactions if 
                     datetime.fromisoformat(t['timestamp']).date() == datetime.now().date()]
        
        stats = {
            'total_today': len(today_txns),
            'fraud_today': sum(1 for t in today_txns if t.get('is_fraud')),
            'amount_today': sum(t.get('amount', 0) for t in today_txns),
            'recent_transactions': today_txns[-5:]
        }
        
        background_tasks.add_task(
            alert_service.send_daily_summary,
            user['email'],
            stats
        )
        
        return {
            'success': True,
            'message': 'Daily summary queued for sending'
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))