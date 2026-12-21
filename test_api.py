# test_api.py
import requests
import json
from datetime import datetime

# Base URL
BASE_URL = "http://localhost:8001"

def test_health():
    """Test health endpoint"""
    response = requests.get(f"{BASE_URL}/health")
    print(f"Health check: {response.status_code}")
    print(response.json())
    print()

def test_prediction():
    """Test fraud prediction"""
    url = f"{BASE_URL}/api/v1/predict"
    
    # Test a normal transaction
    normal_txn = {
        "transaction_id": f"TXN_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        "amount": 1500.00,
        "timestamp": datetime.now().isoformat(),
        "payment_method": "UPI",
        "user_id": "USER_12345",
        "upi_id": "raj@okhdfcbank",
        "ip_address": "192.168.1.100",
        "merchant_name": "Amazon India",
        "merchant_city": "Mumbai",
        "merchant_state": "Maharashtra"
    }
    
    print("Testing Normal Transaction:")
    response = requests.post(url, json=normal_txn)
    print(f"Status: {response.status_code}")
    print(json.dumps(response.json(), indent=2))
    print()
    
    # Test a suspicious transaction
    suspicious_txn = {
        "transaction_id": f"TXN_{datetime.now().strftime('%Y%m%d_%H%M%S')}_HIGH",
        "amount": 150000.00,  # High amount
        "timestamp": datetime.now().isoformat(),
        "payment_method": "CARD",
        "user_id": "USER_12345",
        "card_last_four": "4242",
        "ip_address": "203.0.113.1",  # Foreign IP pattern
        "merchant_name": "Unknown Store",
        "merchant_city": "Dubai",
        "merchant_state": "Dubai"
    }
    
    print("Testing Suspicious Transaction:")
    response = requests.post(url, json=suspicious_txn)
    print(f"Status: {response.status_code}")
    print(json.dumps(response.json(), indent=2))

def test_stats():
    """Test statistics endpoint"""
    response = requests.get(f"{BASE_URL}/api/v1/stats")
    print("Statistics:")
    print(json.dumps(response.json(), indent=2))

if __name__ == "__main__":
    print("=" * 50)
    print("TESTING FRAUD DETECTION API")
    print("=" * 50)
    
    # Test health
    test_health()
    
    # Test predictions
    test_prediction()
    
    # Test stats
    test_stats()