# app/api/endpoints.py
from fastapi import APIRouter, HTTPException, BackgroundTasks
from app.models.transaction import Transaction, TransactionResponse
from app.models.user import User, Card, Alert
from app.services.database import DatabaseService
from datetime import datetime
import logging
import random
from typing import List, Optional

# Create router
router = APIRouter()
logger = logging.getLogger(__name__)

# Initialize database service
db = DatabaseService()

# Simple fraud detection rules (will be replaced with ML later)
def analyze_transaction(transaction: Transaction) -> dict:
    """
    Analyze transaction for fraud risk
    Returns: (is_fraud, probability, risk_level, risk_factors)
    """
    risk_score = 0.0
    risk_factors = []
    
    # Rule 1: High amount (over ₹50,000)
    if transaction.amount > 50000:
        risk_score += 0.3
        risk_factors.append("High amount")
    elif transaction.amount > 100000:
        risk_score += 0.5
        risk_factors.append("Very high amount")
    
    # Rule 2: Late night transaction (11 PM - 5 AM)
    hour = transaction.timestamp.hour
    if hour < 5 or hour > 23:
        risk_score += 0.2
        risk_factors.append("Unusual time")
    
    # Rule 3: Check if this is a new location for the user
    if transaction.merchant_city:
        is_new = db.is_new_location(
            transaction.user_id, 
            transaction.merchant_city, 
            transaction.merchant_state or "Unknown"
        )
        if is_new:
            risk_score += 0.25
            risk_factors.append("New location")
    
    # Rule 4: International transaction (simplified - check if IP not Indian)
    if transaction.ip_address:
        # This is simplified - in production use proper IP geolocation
        if not transaction.ip_address.startswith(('192.168.', '10.', '172.')):
            risk_score += 0.2
            risk_factors.append("International IP")
    
    # Rule 5: Check user's transaction velocity (simplified)
    recent_txns = db.get_user_transactions(transaction.user_id, days=1)
    if len(recent_txns) > 5:
        risk_score += 0.15
        risk_factors.append("High transaction velocity")
    
    # Rule 6: Card recently added? (check if new card)
    if transaction.payment_method == "CARD" and transaction.card_last_four:
        cards = db.get_user_cards(transaction.user_id)
        # If this is a new card not in user's profile, it's risky
        card_known = any(c['card_last_four'] == transaction.card_last_four for c in cards)
        if not card_known and cards:  # User has other cards but this is new
            risk_score += 0.3
            risk_factors.append("New card")
    
    # Rule 7: UPI ID recently added?
    if transaction.payment_method == "UPI" and transaction.upi_id:
        upis = db.get_user_upis(transaction.user_id)
        upi_known = any(u['upi_id'] == transaction.upi_id for u in upis)
        if not upi_known and upis:
            risk_score += 0.25
            risk_factors.append("New UPI ID")
    
    # Determine risk level and fraud status
    if risk_score < 0.3:
        risk_level = "LOW"
        is_fraud = False
    elif risk_score < 0.5:
        risk_level = "MEDIUM"
        is_fraud = False
    elif risk_score < 0.7:
        risk_level = "HIGH"
        is_fraud = True
    else:
        risk_level = "CRITICAL"
        is_fraud = True
    
    return {
        'is_fraud': is_fraud,
        'probability': min(risk_score, 0.95),  # Cap at 0.95
        'risk_level': risk_level,
        'risk_factors': risk_factors
    }

@router.post("/predict", response_model=TransactionResponse)
async def predict_fraud(transaction: Transaction, background_tasks: BackgroundTasks):
    """
    Analyze a transaction for fraud risk and store in database
    """
    try:
        logger.info(f"🔍 Analyzing transaction: {transaction.transaction_id}")
        
        # Analyze the transaction
        analysis = analyze_transaction(transaction)
        
        # Create response
        response = TransactionResponse(
            transaction_id=transaction.transaction_id,
            is_fraud=analysis['is_fraud'],
            fraud_probability=analysis['probability'],
            risk_level=analysis['risk_level'],
            amount_risk=analysis['probability'] if 'High amount' in analysis['risk_factors'] else None,
            location_risk=0.25 if 'New location' in analysis['risk_factors'] else None,
            pattern_risk=0.15 if 'High transaction velocity' in analysis['risk_factors'] else None,
            alert_message=f"Risk factors: {', '.join(analysis['risk_factors'])}" if analysis['risk_factors'] else None,
            timestamp=datetime.now()
        )
        
        # Save to database (in background to not slow down response)
        background_tasks.add_task(
            db.save_transaction,
            transaction.dict(),
            response.dict(),
            analysis['risk_factors']
        )
        
        # Create alert if fraud detected
        if analysis['is_fraud']:
            alert_message = f"🚨 Fraud Alert! Transaction of ₹{transaction.amount:,.2f} at {transaction.merchant_name} detected as {analysis['risk_level']} risk"
            background_tasks.add_task(
                db.create_alert,
                transaction.user_id,
                transaction.transaction_id,
                "FRAUD_ALERT",
                alert_message
            )
            logger.warning(f"⚠️ Fraud detected for transaction {transaction.transaction_id}")
        
        logger.info(f"✅ Analysis complete: {response.risk_level} risk")
        return response
        
    except Exception as e:
        logger.error(f"❌ Error in prediction: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# ========== USER ENDPOINTS ==========

@router.post("/user/register")
async def register_user(user: User):
    """Register a new user"""
    try:
        logger.info(f"📝 Registering user: {user.user_id}")
        
        # Check if user exists
        existing = db.get_user(user.user_id)
        if existing:
            raise HTTPException(status_code=400, detail="User already exists")
        
        # Create user
        success = db.create_user(user.dict())
        
        if success:
            logger.info(f"✅ User registered: {user.user_id}")
            return {
                "success": True,
                "message": "User registered successfully",
                "user_id": user.user_id
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to register user")
            
    except Exception as e:
        # If it's an HTTPException (like 400 User already exists), re-raise it
        if isinstance(e, HTTPException):
            raise e
        logger.error(f"❌ Error registering user: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/user/{user_id}")
async def get_user(user_id: str):
    """Get user details"""
    try:
        user = db.get_user(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Get user's cards and UPIs
        cards = db.get_user_cards(user_id)
        upis = db.get_user_upis(user_id)
        
        return {
            "user": user,
            "cards": cards,
            "upis": upis
        }
    except Exception as e:
        logger.error(f"❌ Error getting user: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/user/{user_id}")
async def delete_user(user_id: str):
    """Delete a user and related data (cards, upis, transactions, alerts, locations)"""
    try:
        existing = db.get_user(user_id)
        if not existing:
            raise HTTPException(status_code=404, detail="User not found")

        success = db.delete_user(user_id)
        if success:
            logger.info(f"🗑️ User deleted: {user_id}")
            return {"success": True, "message": "User deleted"}
        else:
            raise HTTPException(status_code=500, detail="Failed to delete user")
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        logger.error(f"❌ Error deleting user: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# ========== CARD ENDPOINTS ==========

@router.post("/user/{user_id}/cards")
async def add_card(user_id: str, card_last_four: str, card_type: str):
    """Add a card to user account"""
    try:
        logger.info(f"💳 Adding card to user: {user_id}")
        
        # Validate
        if len(card_last_four) != 4 or not card_last_four.isdigit():
            raise HTTPException(status_code=400, detail="Card last four must be 4 digits")
        
        # Check if user exists
        user = db.get_user(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Add card
        success = db.add_card(user_id, card_last_four, card_type)

        if success:
            logger.info(f"✅ Card added: ****{card_last_four}")
            return {
                "success": True,
                "message": f"Card ending in {card_last_four} added successfully"
            }
        else:
            # Determine if failure was due to duplicate card
            try:
                cards = db.get_user_cards(user_id)
                if any(c.get('card_last_four') == card_last_four for c in cards):
                    raise HTTPException(status_code=400, detail="Card already exists")
            except HTTPException:
                raise
            except Exception:
                # ignore errors checking cards and fall through
                pass

            raise HTTPException(status_code=500, detail="Failed to add card")
            
    except Exception as e:
        logger.error(f"❌ Error adding card: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/user/{user_id}/cards")
async def get_cards(user_id: str):
    """Get all cards for a user"""
    try:
        cards = db.get_user_cards(user_id)
        return {
            "user_id": user_id,
            "cards": cards
        }
    except Exception as e:
        logger.error(f"❌ Error getting cards: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/user/{user_id}/cards/{card_last_four}/toggle")
async def toggle_card(user_id: str, card_last_four: str, active: bool):
    """Enable or disable a card"""
    try:
        success = db.toggle_card(user_id, card_last_four, active)
        
        if success:
            status = "enabled" if active else "disabled"
            return {
                "success": True,
                "message": f"Card ending in {card_last_four} {status}"
            }
        else:
            raise HTTPException(status_code=404, detail="Card not found")
            
    except Exception as e:
        logger.error(f"❌ Error toggling card: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# ========== UPI ENDPOINTS ==========

@router.post("/user/{user_id}/upi")
async def add_upi(user_id: str, upi_id: str):
    """Add UPI ID to user account"""
    try:
        logger.info(f"📱 Adding UPI to user: {user_id}")
        
        # Basic UPI validation
        if '@' not in upi_id:
            raise HTTPException(status_code=400, detail="Invalid UPI ID format")
        
        # Check if user exists
        user = db.get_user(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Add UPI
        success = db.add_upi(user_id, upi_id)
        
        if success:
            logger.info(f"✅ UPI added: {upi_id}")
            return {
                "success": True,
                "message": f"UPI ID {upi_id} added successfully"
            }
        else:
            # If add failed, determine why: duplicate for this user or owned by another user
            try:
                user_upis = db.get_user_upis(user_id)
                if any(u.get('upi_id') == upi_id for u in user_upis):
                    raise HTTPException(status_code=400, detail="UPI already exists for this user")

                owner = db.get_upi_owner(upi_id)
                if owner and owner != user_id:
                    raise HTTPException(status_code=400, detail="UPI already in use by another user")
            except HTTPException:
                raise
            except Exception:
                pass

            raise HTTPException(status_code=500, detail="Failed to add UPI")
            
    except Exception as e:
        logger.error(f"❌ Error adding UPI: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/user/{user_id}/upi")
async def get_upis(user_id: str):
    """Get all UPI IDs for a user"""
    try:
        upis = db.get_user_upis(user_id)
        return {
            "user_id": user_id,
            "upis": upis
        }
    except Exception as e:
        logger.error(f"❌ Error getting UPIs: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# ========== TRANSACTION ENDPOINTS ==========

@router.get("/user/{user_id}/transactions")
async def get_user_transactions(
    user_id: str, 
    days: int = 30, 
    limit: int = 100
):
    """Get user's transaction history"""
    try:
        transactions = db.get_user_transactions(user_id, days, limit)
        
        # Get user's locations
        locations = db.get_user_locations(user_id)
        
        return {
            "user_id": user_id,
            "transaction_count": len(transactions),
            "transactions": transactions,
            "known_locations": locations
        }
    except Exception as e:
        logger.error(f"❌ Error getting transactions: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/transactions/{transaction_id}")
async def get_transaction(transaction_id: str):
    """Get single transaction details"""
    try:
        transaction = db.get_transaction(transaction_id)
        if not transaction:
            raise HTTPException(status_code=404, detail="Transaction not found")
        return transaction
    except Exception as e:
        logger.error(f"❌ Error getting transaction: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# ========== ALERT ENDPOINTS ==========

@router.get("/user/{user_id}/alerts")
async def get_user_alerts(
    user_id: str, 
    unread_only: bool = False,
    limit: int = 20
):
    """Get alerts for user"""
    try:
        alerts = db.get_user_alerts(user_id, unread_only, limit)
        return {
            "user_id": user_id,
            "alert_count": len(alerts),
            "unread_count": sum(1 for a in alerts if not a['is_read']),
            "alerts": alerts
        }
    except Exception as e:
        logger.error(f"❌ Error getting alerts: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/alerts/{alert_id}/read")
async def mark_alert_read(alert_id: str):
    """Mark alert as read"""
    try:
        success = db.mark_alert_read(alert_id)
        if success:
            return {"success": True, "message": "Alert marked as read"}
        else:
            raise HTTPException(status_code=404, detail="Alert not found")
    except Exception as e:
        logger.error(f"❌ Error marking alert read: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# ========== STATISTICS ENDPOINTS ==========

@router.get("/stats")
async def get_global_stats():
    """Get global statistics"""
    try:
        stats = db.get_stats()
        return stats
    except Exception as e:
        logger.error(f"❌ Error getting stats: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/user/{user_id}/stats")
async def get_user_stats(user_id: str):
    """Get statistics for specific user"""
    try:
        stats = db.get_stats(user_id)
        
        # Add user-specific info
        transactions = db.get_user_transactions(user_id, days=30)
        locations = db.get_user_locations(user_id)
        
        stats.update({
            "recent_transactions": len(transactions),
            "unique_locations": len(locations),
            "cards_count": len(db.get_user_cards(user_id)),
            "upis_count": len(db.get_user_upis(user_id))
        })
        
        return stats
    except Exception as e:
        logger.error(f"❌ Error getting user stats: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# ========== LOCATION ENDPOINTS ==========

@router.get("/user/{user_id}/locations")
async def get_user_locations(user_id: str):
    """Get all locations where user has transacted"""
    try:
        locations = db.get_user_locations(user_id)
        
        # Format for map display
        map_data = {
            "type": "FeatureCollection",
            "features": []
        }
        
        for loc in locations:
            # Get sample transactions from this location
            transactions = db.get_user_transactions(user_id, days=30)
            loc_transactions = [t for t in transactions if t.get('merchant_city') == loc['city']]
            
            feature = {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [72.8777, 19.0760]  # Default Mumbai coordinates
                },
                "properties": {
                    "city": loc['city'],
                    "state": loc['state'],
                    "visit_count": loc['visit_count'],
                    "first_seen": loc['first_seen'],
                    "last_seen": loc['last_seen'],
                    "transaction_count": len(loc_transactions)
                }
            }
            map_data["features"].append(feature)
        
        return map_data
    except Exception as e:
        logger.error(f"❌ Error getting locations: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# ========== HEALTH CHECK ==========

@router.get("/health")
async def health_check():
    """Health check endpoint with database status"""
    try:
        # Test database connection
        db.get_connection()
        db_status = "connected"
    except:
        db_status = "disconnected"
    
    return {
        "status": "healthy",
        "database": db_status,
        "timestamp": datetime.now().isoformat()
    }