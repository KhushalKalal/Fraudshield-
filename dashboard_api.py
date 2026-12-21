# app/api/dashboard_api.py
from fastapi import APIRouter, HTTPException
from app.services.database import DatabaseService
from datetime import datetime, timedelta
import logging
from typing import Optional

router = APIRouter(prefix="/dashboard", tags=["dashboard"])
logger = logging.getLogger(__name__)
db = DatabaseService()

@router.get("/stats/{user_id}")
async def get_dashboard_stats(user_id: str, days: int = 30):
    """Get comprehensive dashboard statistics"""
    try:
        transactions = db.get_user_transactions(user_id, days=days)
        
        # Calculate statistics
        total_txns = len(transactions)
        fraud_txns = sum(1 for t in transactions if t.get('is_fraud', False))
        total_amount = sum(t.get('amount', 0) for t in transactions)
        fraud_amount = sum(t.get('amount', 0) for t in transactions if t.get('is_fraud', False))
        
        # Risk distribution
        risk_dist = {
            'LOW': 0,
            'MEDIUM': 0,
            'HIGH': 0,
            'CRITICAL': 0
        }
        
        for t in transactions:
            level = t.get('risk_level', 'LOW')
            if level in risk_dist:
                risk_dist[level] += 1
        
        # Daily transaction counts for chart
        daily_stats = {}
        for i in range(7):
            date = (datetime.now() - timedelta(days=i)).date()
            daily_stats[date.isoformat()] = {
                'total': 0,
                'fraud': 0,
                'amount': 0
            }
        
        for t in transactions:
            txn_date = datetime.fromisoformat(t['timestamp']).date()
            if txn_date.isoformat() in daily_stats:
                daily_stats[txn_date.isoformat()]['total'] += 1
                daily_stats[txn_date.isoformat()]['amount'] += t.get('amount', 0)
                if t.get('is_fraud'):
                    daily_stats[txn_date.isoformat()]['fraud'] += 1
        
        return {
            'summary': {
                'total_transactions': total_txns,
                'fraud_transactions': fraud_txns,
                'fraud_rate': round((fraud_txns / total_txns * 100) if total_txns > 0 else 0, 2),
                'total_amount': round(total_amount, 2),
                'fraud_amount': round(fraud_amount, 2),
                'avg_transaction': round(total_amount / total_txns if total_txns > 0 else 0, 2)
            },
            'risk_distribution': risk_dist,
            'daily_stats': daily_stats,
            'period_days': days
        }
    
    except Exception as e:
        logger.error(f"Error getting dashboard stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/alerts/{user_id}")
async def get_dashboard_alerts(user_id: str, limit: int = 20):
    """Get alerts for dashboard"""
    try:
        alerts = db.get_user_alerts(user_id, limit=limit)
        
        # Format alerts for display
        formatted_alerts = []
        for alert in alerts:
            formatted_alerts.append({
                'id': alert.get('alert_id'),
                'type': alert.get('alert_type'),
                'message': alert.get('message'),
                'time': alert.get('created_at'),
                'read': alert.get('is_read', False),
                'icon': '🚨' if 'FRAUD' in alert.get('alert_type', '') else '⚠️'
            })
        
        return {
            'alerts': formatted_alerts,
            'unread_count': sum(1 for a in alerts if not a.get('is_read', False))
        }
    
    except Exception as e:
        logger.error(f"Error getting alerts: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/locations/{user_id}")
async def get_location_data(user_id: str):
    """Get location data for map visualization"""
    try:
        transactions = db.get_user_transactions(user_id, days=30)
        
        locations = []
        for t in transactions:
            if t.get('latitude') and t.get('longitude'):
                locations.append({
                    'id': t.get('transaction_id'),
                    'name': t.get('merchant_name', 'Unknown'),
                    'city': t.get('merchant_city', 'Unknown'),
                    'lat': t.get('latitude'),
                    'lng': t.get('longitude'),
                    'amount': t.get('amount'),
                    'risk': t.get('risk_level', 'LOW'),
                    'is_fraud': t.get('is_fraud', False),
                    'time': t.get('timestamp')
                })
        
        return {'locations': locations}
    
    except Exception as e:
        logger.error(f"Error getting locations: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/transactions/recent/{user_id}")
async def get_recent_transactions_api(user_id: str, limit: int = 20):
    """Get recent transactions for dashboard"""
    try:
        transactions = db.get_user_transactions(user_id, days=30, limit=limit)
        
        formatted = []
        for t in transactions:
            formatted.append({
                'id': t.get('transaction_id'),
                'merchant': t.get('merchant_name', 'Unknown'),
                'amount': t.get('amount'),
                'date': t.get('timestamp'),
                'risk': t.get('risk_level', 'LOW'),
                'is_fraud': t.get('is_fraud', False),
                'city': t.get('merchant_city', 'Unknown')
            })
        
        return {'transactions': formatted}
    
    except Exception as e:
        logger.error(f"Error getting transactions: {e}")
        raise HTTPException(status_code=500, detail=str(e))