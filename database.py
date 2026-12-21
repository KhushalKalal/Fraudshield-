# app/services/database.py
import sqlite3
import json
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import logging

logger = logging.getLogger(__name__)

class DatabaseService:
    def __init__(self, db_path="data/fraud_detection.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Create all tables if they don't exist"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                email TEXT UNIQUE,
                phone TEXT UNIQUE,
                name TEXT,
                city TEXT,
                state TEXT,
                pincode TEXT,
                created_at TEXT,
                alert_on_high_amount INTEGER DEFAULT 1,
                high_amount_threshold REAL DEFAULT 50000
            )
        ''')
        
        # Cards table (only last 4 digits)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS cards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                card_last_four TEXT,
                card_type TEXT,
                is_active INTEGER DEFAULT 1,
                added_at TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id),
                UNIQUE(user_id, card_last_four)
            )
        ''')
        
        # UPI IDs table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS upi_ids (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                upi_id TEXT UNIQUE,
                is_active INTEGER DEFAULT 1,
                added_at TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        ''')
        
        # Transactions table (enhanced)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transactions (
                transaction_id TEXT PRIMARY KEY,
                user_id TEXT,
                amount REAL,
                timestamp TEXT,
                payment_method TEXT,
                card_last_four TEXT,
                upi_id TEXT,
                ip_address TEXT,
                merchant_name TEXT,
                merchant_city TEXT,
                merchant_state TEXT,
                latitude REAL,
                longitude REAL,
                is_fraud INTEGER,
                fraud_probability REAL,
                risk_level TEXT,
                risk_factors TEXT,
                created_at TEXT
            )
        ''')
        
        # Alerts table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS alerts (
                alert_id TEXT PRIMARY KEY,
                user_id TEXT,
                transaction_id TEXT,
                alert_type TEXT,
                message TEXT,
                is_read INTEGER DEFAULT 0,
                created_at TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id),
                FOREIGN KEY (transaction_id) REFERENCES transactions(transaction_id)
            )
        ''')
        
        # User locations table (for pattern analysis)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_locations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                city TEXT,
                state TEXT,
                ip_address TEXT,
                first_seen TEXT,
                last_seen TEXT,
                visit_count INTEGER DEFAULT 1,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        ''')
        
        conn.commit()
        conn.close()
        logger.info("✅ Database initialized successfully")
    
    def get_connection(self):
        """Get database connection"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # This lets us access columns by name
        return conn
    
    # ========== USER METHODS ==========
    
    def create_user(self, user_data: Dict) -> bool:
        """Create a new user"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO users 
                (user_id, email, phone, name, city, state, pincode, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                user_data['user_id'],
                user_data['email'],
                user_data['phone'],
                user_data['name'],
                user_data.get('city', ''),
                user_data.get('state', ''),
                user_data.get('pincode', ''),
                datetime.now().isoformat()
            ))
            conn.commit()
            return True
        except Exception as e:
            logger.error(f"Error creating user: {e}")
            return False
        finally:
            conn.close()
    
    def get_user(self, user_id: str) -> Optional[Dict]:
        """Get user by ID"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
        row = cursor.fetchone()
        conn.close()
        
        return dict(row) if row else None

    def delete_user(self, user_id: str) -> bool:
        """Delete a user and related records (cards, upis, transactions, alerts, locations)"""
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            # Remove dependent records first
            cursor.execute('DELETE FROM cards WHERE user_id = ?', (user_id,))
            cursor.execute('DELETE FROM upi_ids WHERE user_id = ?', (user_id,))
            cursor.execute('DELETE FROM transactions WHERE user_id = ?', (user_id,))
            cursor.execute('DELETE FROM alerts WHERE user_id = ?', (user_id,))
            cursor.execute('DELETE FROM user_locations WHERE user_id = ?', (user_id,))

            # Delete the user
            cursor.execute('DELETE FROM users WHERE user_id = ?', (user_id,))
            conn.commit()
            return cursor.rowcount > 0
        except Exception as e:
            logger.error(f"Error deleting user {user_id}: {e}")
            return False
        finally:
            conn.close()
    
    # ========== CARD METHODS ==========
    
    def add_card(self, user_id: str, card_last_four: str, card_type: str) -> bool:
        """Add a card to user account"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO cards (user_id, card_last_four, card_type, added_at)
                VALUES (?, ?, ?, ?)
            ''', (user_id, card_last_four, card_type, datetime.now().isoformat()))
            conn.commit()
            return True
        except Exception as e:
            logger.error(f"Error adding card: {e}")
            return False
        finally:
            conn.close()
    
    def get_user_cards(self, user_id: str) -> List[Dict]:
        """Get all cards for a user"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM cards 
            WHERE user_id = ? AND is_active = 1
            ORDER BY added_at DESC
        ''', (user_id,))
        
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    def toggle_card(self, user_id: str, card_last_four: str, active: bool) -> bool:
        """Enable or disable a card"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                UPDATE cards 
                SET is_active = ? 
                WHERE user_id = ? AND card_last_four = ?
            ''', (1 if active else 0, user_id, card_last_four))
            conn.commit()
            return cursor.rowcount > 0
        except Exception as e:
            logger.error(f"Error toggling card: {e}")
            return False
        finally:
            conn.close()
    
    # ========== UPI METHODS ==========
    
    def add_upi(self, user_id: str, upi_id: str) -> bool:
        """Add UPI ID to user account"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO upi_ids (user_id, upi_id, added_at)
                VALUES (?, ?, ?)
            ''', (user_id, upi_id, datetime.now().isoformat()))
            conn.commit()
            return True
        except Exception as e:
            logger.error(f"Error adding UPI: {e}")
            return False
        finally:
            conn.close()
    
    def get_user_upis(self, user_id: str) -> List[Dict]:
        """Get all UPI IDs for a user"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM upi_ids 
            WHERE user_id = ? AND is_active = 1
            ORDER BY added_at DESC
        ''', (user_id,))
        
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]

    def get_upi_owner(self, upi_id: str) -> Optional[str]:
        """Return user_id who owns the given UPI ID, or None"""
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT user_id FROM upi_ids WHERE upi_id = ?', (upi_id,))
            row = cursor.fetchone()
            return row['user_id'] if row else None
        except Exception as e:
            logger.error(f"Error fetching UPI owner for {upi_id}: {e}")
            return None
        finally:
            conn.close()
    
    # ========== TRANSACTION METHODS ==========
    
    def save_transaction(self, transaction: Dict, prediction: Dict, risk_factors: List[str] = None):
        """Save transaction to database"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # Get location from IP (simplified - you can enhance this)
            location = self.get_location_from_ip(transaction.get('ip_address', ''))
            
            cursor.execute('''
                INSERT INTO transactions 
                (transaction_id, user_id, amount, timestamp, payment_method,
                 card_last_four, upi_id, ip_address, merchant_name, 
                 merchant_city, merchant_state, latitude, longitude,
                 is_fraud, fraud_probability, risk_level, risk_factors, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                transaction.get('transaction_id'),
                transaction.get('user_id'),
                transaction.get('amount'),
                transaction.get('timestamp'),
                transaction.get('payment_method'),
                transaction.get('card_last_four'),
                transaction.get('upi_id'),
                transaction.get('ip_address'),
                transaction.get('merchant_name'),
                transaction.get('merchant_city'),
                transaction.get('merchant_state'),
                location.get('latitude', 0),
                location.get('longitude', 0),
                1 if prediction.get('is_fraud') else 0,
                prediction.get('fraud_probability', 0),
                prediction.get('risk_level', 'UNKNOWN'),
                json.dumps(risk_factors or []),
                datetime.now().isoformat()
            ))
            conn.commit()
            
            # Update user location patterns
            self.update_user_location(
                transaction.get('user_id'),
                transaction.get('merchant_city'),
                transaction.get('merchant_state'),
                transaction.get('ip_address')
            )
            
        except Exception as e:
            logger.error(f"Error saving transaction: {e}")
        finally:
            conn.close()
    
    def get_user_transactions(self, user_id: str, days: int = 30, limit: int = 100) -> List[Dict]:
        """Get recent transactions for a user"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        
        cursor.execute('''
            SELECT * FROM transactions 
            WHERE user_id = ? AND timestamp > ?
            ORDER BY timestamp DESC
            LIMIT ?
        ''', (user_id, cutoff, limit))
        
        rows = cursor.fetchall()
        conn.close()
        
        transactions = []
        for row in rows:
            txn = dict(row)
            if txn['risk_factors']:
                txn['risk_factors'] = json.loads(txn['risk_factors'])
            transactions.append(txn)
        
        return transactions
    
    def get_transaction(self, transaction_id: str) -> Optional[Dict]:
        """Get single transaction by ID"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM transactions WHERE transaction_id = ?', (transaction_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            txn = dict(row)
            if txn['risk_factors']:
                txn['risk_factors'] = json.loads(txn['risk_factors'])
            return txn
        return None
    
    # ========== ALERT METHODS ==========
    
    def create_alert(self, user_id: str, transaction_id: str, alert_type: str, message: str) -> str:
        """Create an alert for user"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        alert_id = f"ALT_{datetime.now().strftime('%Y%m%d%H%M%S')}_{user_id[-4:]}"
        
        try:
            cursor.execute('''
                INSERT INTO alerts (alert_id, user_id, transaction_id, alert_type, message, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (alert_id, user_id, transaction_id, alert_type, message, datetime.now().isoformat()))
            conn.commit()
            return alert_id
        except Exception as e:
            logger.error(f"Error creating alert: {e}")
            return None
        finally:
            conn.close()
    
    def get_user_alerts(self, user_id: str, unread_only: bool = False, limit: int = 20) -> List[Dict]:
        """Get alerts for user"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        query = 'SELECT * FROM alerts WHERE user_id = ?'
        params = [user_id]
        
        if unread_only:
            query += ' AND is_read = 0'
        
        query += ' ORDER BY created_at DESC LIMIT ?'
        params.append(limit)
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def mark_alert_read(self, alert_id: str) -> bool:
        """Mark alert as read"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('UPDATE alerts SET is_read = 1 WHERE alert_id = ?', (alert_id,))
            conn.commit()
            return cursor.rowcount > 0
        except Exception as e:
            logger.error(f"Error marking alert read: {e}")
            return False
        finally:
            conn.close()
    
    # ========== LOCATION METHODS ==========
    
    def update_user_location(self, user_id: str, city: str, state: str, ip_address: str):
        """Update user's location patterns"""
        if not city or city == 'Unknown':
            return
        
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # Check if location exists
            cursor.execute('''
                SELECT * FROM user_locations 
                WHERE user_id = ? AND city = ? AND state = ?
            ''', (user_id, city, state))
            
            existing = cursor.fetchone()
            
            if existing:
                # Update existing
                cursor.execute('''
                    UPDATE user_locations 
                    SET last_seen = ?, visit_count = visit_count + 1
                    WHERE user_id = ? AND city = ? AND state = ?
                ''', (datetime.now().isoformat(), user_id, city, state))
            else:
                # Insert new
                cursor.execute('''
                    INSERT INTO user_locations 
                    (user_id, city, state, ip_address, first_seen, last_seen)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (user_id, city, state, ip_address, datetime.now().isoformat(), datetime.now().isoformat()))
            
            conn.commit()
        except Exception as e:
            logger.error(f"Error updating location: {e}")
        finally:
            conn.close()
    
    def get_user_locations(self, user_id: str) -> List[Dict]:
        """Get all locations where user has transacted"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM user_locations 
            WHERE user_id = ?
            ORDER BY visit_count DESC, last_seen DESC
        ''', (user_id,))
        
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    def is_new_location(self, user_id: str, city: str, state: str) -> bool:
        """Check if this is a new location for the user"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT COUNT(*) as count FROM user_locations 
            WHERE user_id = ? AND city = ? AND state = ?
        ''', (user_id, city, state))
        
        row = cursor.fetchone()
        conn.close()
        
        return row[0] == 0
    
    # ========== STATISTICS METHODS ==========
    
    def get_stats(self, user_id: str = None) -> Dict:
        """Get statistics"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        stats = {}
        
        if user_id:
            # User-specific stats
            cursor.execute('''
                SELECT 
                    COUNT(*) as total,
                    SUM(is_fraud) as fraud_count,
                    AVG(fraud_probability) as avg_risk,
                    AVG(amount) as avg_amount
                FROM transactions 
                WHERE user_id = ?
            ''', (user_id,))
        else:
            # Global stats
            cursor.execute('''
                SELECT 
                    COUNT(*) as total,
                    SUM(is_fraud) as fraud_count,
                    AVG(fraud_probability) as avg_risk,
                    AVG(amount) as avg_amount
                FROM transactions
            ''')
        
        row = cursor.fetchone()
        if row:
            stats = {
                'total_transactions': row[0] or 0,
                'fraud_transactions': row[1] or 0,
                'avg_risk': float(row[2] or 0) * 100,
                'avg_amount': float(row[3] or 0)
            }
            
            if stats['total_transactions'] > 0:
                stats['fraud_rate'] = (stats['fraud_transactions'] / stats['total_transactions']) * 100
        
        conn.close()
        return stats
    
    def get_location_from_ip(self, ip_address: str) -> Dict:
        """Get approximate location from IP (simplified for India)"""
        # This is a simplified version - in production, use a proper IP geolocation API
        import random
        
        # Indian cities for demo
        indian_cities = [
            {'city': 'Mumbai', 'state': 'Maharashtra', 'lat': 19.0760, 'lon': 72.8777},
            {'city': 'Delhi', 'state': 'Delhi', 'lat': 28.6139, 'lon': 77.2090},
            {'city': 'Bangalore', 'state': 'Karnataka', 'lat': 12.9716, 'lon': 77.5946},
            {'city': 'Chennai', 'state': 'Tamil Nadu', 'lat': 13.0827, 'lon': 80.2707},
            {'city': 'Kolkata', 'state': 'West Bengal', 'lat': 22.5726, 'lon': 88.3639},
            {'city': 'Hyderabad', 'state': 'Telangana', 'lat': 17.3850, 'lon': 78.4867},
            {'city': 'Pune', 'state': 'Maharashtra', 'lat': 18.5204, 'lon': 73.8567},
            {'city': 'Ahmedabad', 'state': 'Gujarat', 'lat': 23.0225, 'lon': 72.5714}
        ]
        
        # For demo, return random Indian city
        # In production, you'd use a real IP geolocation service
        city = random.choice(indian_cities)
        
        return {
            'latitude': city['lat'],
            'longitude': city['lon'],
            'city': city['city'],
            'state': city['state'],
            'country': 'India'
        }
        