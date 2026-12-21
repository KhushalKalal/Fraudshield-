import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
import json
import os
from typing import Dict, Optional

logger = logging.getLogger(__name__)

class AlertService:
    def __init__(self):
        # Email configuration (use environment variables in production)
        self.smtp_server = "smtp.gmail.com"
        self.smtp_port = 587
        self.sender_email = "nnm33679@gmail.com"  # Replace with your email
        self.sender_password = "123456789"  # Replace with app password
        self.alerts_log = "data/alerts.log"
        
        # Ensure alerts directory exists
        os.makedirs("data", exist_ok=True)
    
    async def send_fraud_alert(self, user_email: str, transaction: Dict, risk_data: Dict):
        """Send email alert for fraud detection"""
        try:
            subject = f"🚨 FRAUD ALERT: Suspicious Transaction of ₹{transaction.get('amount', 0)}"
            
            # Create email body
            body = self._create_alert_email(transaction, risk_data)
            
            # Send email
            success = await self._send_email(user_email, subject, body)
            
            if success:
                logger.info(f"✅ Fraud alert sent to {user_email}")
                
                # Log the alert
                self._log_alert({
                    'type': 'fraud_alert',
                    'user_email': user_email,
                    'transaction_id': transaction.get('transaction_id'),
                    'amount': transaction.get('amount'),
                    'risk_level': risk_data.get('risk_level'),
                    'timestamp': datetime.now().isoformat()
                })
            else:
                logger.error(f"❌ Failed to send alert to {user_email}")
                
        except Exception as e:
            logger.error(f"Error sending fraud alert: {e}")
    
    async def send_login_alert(self, user_email: str, device_info: Dict):
        """Send alert for new device login"""
        try:
            subject = "🔐 New Login Detected on Your Account"
            
            body = f"""
            <html>
            <body style="font-family: Arial, sans-serif; padding: 20px;">
                <h2 style="color: #1e3c72;">New Login Alert</h2>
                <p>We detected a new login to your account:</p>
                
                <div style="background: #f5f5f5; padding: 15px; border-radius: 8px; margin: 15px 0;">
                    <p><strong>📍 Location:</strong> {device_info.get('city', 'Unknown')}, {device_info.get('country', 'Unknown')}</p>
                    <p><strong>💻 Device:</strong> {device_info.get('device', 'Unknown')}</p>
                    <p><strong>🌐 IP Address:</strong> {device_info.get('ip', 'Unknown')}</p>
                    <p><strong>⏰ Time:</strong> {datetime.now().strftime('%d %b %Y, %I:%M %p')}</p>
                </div>
                
                <p>If this was you, you can ignore this alert.</p>
                <p>If you don't recognize this activity, please:</p>
                <ul>
                    <li>Change your password immediately</li>
                    <li>Contact support</li>
                    <li>Review recent transactions</li>
                </ul>
                
                <hr style="margin: 20px 0;">
                <p style="color: #666; font-size: 12px;">This is an automated message from FraudShield India</p>
            </body>
            </html>
            """
            
            await self._send_email(user_email, subject, body)
            
        except Exception as e:
            logger.error(f"Error sending login alert: {e}")
    
    async def send_daily_summary(self, user_email: str, stats: Dict):
        """Send daily transaction summary"""
        try:
            subject = f"📊 Your Daily Transaction Summary - {datetime.now().strftime('%d %b %Y')}"
            
            body = f"""
            <html>
            <body style="font-family: Arial, sans-serif; padding: 20px;">
                <h2 style="color: #1e3c72;">Daily Transaction Summary</h2>
                
                <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin: 20px 0;">
                    <div style="background: #f0f2f5; padding: 15px; border-radius: 8px; text-align: center;">
                        <div style="font-size: 24px; font-weight: bold; color: #1e3c72;">{stats.get('total_today', 0)}</div>
                        <div style="color: #666;">Transactions</div>
                    </div>
                    <div style="background: #f0f2f5; padding: 15px; border-radius: 8px; text-align: center;">
                        <div style="font-size: 24px; font-weight: bold; color: #c62828;">{stats.get('fraud_today', 0)}</div>
                        <div style="color: #666;">Fraud Detected</div>
                    </div>
                    <div style="background: #f0f2f5; padding: 15px; border-radius: 8px; text-align: center;">
                        <div style="font-size: 24px; font-weight: bold; color: #2e7d32;">₹{stats.get('amount_today', 0)}</div>
                        <div style="color: #666;">Total Amount</div>
                    </div>
                </div>
                
                <h3>Recent Transactions:</h3>
                <table style="width: 100%; border-collapse: collapse;">
                    <tr style="background: #1e3c72; color: white;">
                        <th style="padding: 8px;">Merchant</th>
                        <th style="padding: 8px;">Amount</th>
                        <th style="padding: 8px;">Risk</th>
                    </tr>
                    {self._format_transactions(stats.get('recent_transactions', []))}
                </table>
                
                <p style="margin-top: 20px;">
                    <a href="http://localhost:8000/dashboard" style="background: #1e3c72; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">
                        View Dashboard
                    </a>
                </p>
            </body>
            </html>
            """
            
            await self._send_email(user_email, subject, body)
            
        except Exception as e:
            logger.error(f"Error sending daily summary: {e}")
    
    def _create_alert_email(self, transaction: Dict, risk_data: Dict) -> str:
        """Create HTML email for fraud alert"""
        risk_color = {
            'HIGH': '#c62828',
            'CRITICAL': '#b71c1c',
            'MEDIUM': '#f57c00',
            'LOW': '#2e7d32'
        }.get(risk_data.get('risk_level', 'LOW'), '#666')
        
        return f"""
        <html>
        <body style="font-family: Arial, sans-serif; padding: 20px; max-width: 600px;">
            <div style="background: linear-gradient(135deg, #1e3c72, #2a5298); color: white; padding: 20px; border-radius: 10px; margin-bottom: 20px;">
                <h1 style="margin: 0;">🚨 Fraud Alert</h1>
            </div>
            
            <div style="background: #f5f5f5; padding: 20px; border-radius: 10px;">
                <h2 style="color: {risk_color};">{risk_data.get('risk_level', 'HIGH')} RISK TRANSACTION DETECTED</h2>
                
                <table style="width: 100%; margin: 20px 0;">
                    <tr>
                        <td><strong>Amount:</strong></td>
                        <td style="font-size: 20px;">₹{transaction.get('amount', 0)}</td>
                    </tr>
                    <tr>
                        <td><strong>Merchant:</strong></td>
                        <td>{transaction.get('merchant_name', 'Unknown')}</td>
                    </tr>
                    <tr>
                        <td><strong>Location:</strong></td>
                        <td>{transaction.get('merchant_city', 'Unknown')}, {transaction.get('merchant_state', '')}</td>
                    </tr>
                    <tr>
                        <td><strong>Time:</strong></td>
                        <td>{datetime.now().strftime('%d %b %Y, %I:%M %p')}</td>
                    </tr>
                    <tr>
                        <td><strong>Payment Method:</strong></td>
                        <td>{transaction.get('payment_method', 'Unknown')}</td>
                    </tr>
                </table>
                
                <div style="background: {risk_color}; color: white; padding: 15px; border-radius: 5px; margin: 20px 0;">
                    <strong>Risk Factors:</strong> {risk_data.get('explanation', 'Suspicious transaction detected')}
                </div>
                
                <h3>Recommended Actions:</h3>
                <ul>
                    <li>Review this transaction immediately</li>
                    <li>If not authorized, block your card</li>
                    <li>Contact customer support</li>
                </ul>
            </div>
            
            <div style="text-align: center; margin-top: 20px;">
                <a href="http://localhost:8000/dashboard" style="background: #1e3c72; color: white; padding: 12px 25px; text-decoration: none; border-radius: 5px; margin-right: 10px;">
                    View Details
                </a>
                <a href="http://localhost:8000/api/v1/user/USER_TEST_002/cards/toggle" style="background: #c62828; color: white; padding: 12px 25px; text-decoration: none; border-radius: 5px;">
                    Block Card
                </a>
            </div>
            
            <hr style="margin: 20px 0;">
            <p style="color: #666; font-size: 12px;">This is an automated alert from FraudShield India. If you need assistance, please contact support.</p>
        </body>
        </html>
        """
    
    def _format_transactions(self, transactions: list) -> str:
        """Format transactions for email table"""
        if not transactions:
            return "<tr><td colspan='3' style='padding: 8px;'>No transactions today</td></tr>"
        
        rows = ""
        for t in transactions[:5]:
            risk_color = '#c62828' if t.get('is_fraud') else '#2e7d32'
            rows += f"""
            <tr>
                <td style="padding: 8px; border-bottom: 1px solid #ddd;">{t.get('merchant', 'Unknown')}</td>
                <td style="padding: 8px; border-bottom: 1px solid #ddd;">₹{t.get('amount', 0)}</td>
                <td style="padding: 8px; border-bottom: 1px solid #ddd; color: {risk_color};">{t.get('risk', 'LOW')}</td>
            </tr>
            """
        return rows
    
    async def _send_email(self, to_email: str, subject: str, body: str) -> bool:
        """Send email using SMTP"""
        try:
            # For development, just log the email
            logger.info(f"📧 Email would be sent to: {to_email}")
            logger.info(f"📧 Subject: {subject}")
            
            # In production, uncomment this:
            """
            msg = MIMEMultipart()
            msg['From'] = self.sender_email
            msg['To'] = to_email
            msg['Subject'] = subject
            
            msg.attach(MIMEText(body, 'html'))
            
            server = smtplib.SMTP(self.smtp_server, self.smtp_port)
            server.starttls()
            server.login(self.sender_email, self.sender_password)
            server.send_message(msg)
            server.quit()
            """
            
            return True
            
        except Exception as e:
            logger.error(f"Email sending failed: {e}")
            return False
    
    def _log_alert(self, alert_data: Dict):
        """Log alert to file"""
        try:
            with open(self.alerts_log, 'a') as f:
                f.write(json.dumps(alert_data) + '\n')
        except Exception as e:
            logger.error(f"Failed to log alert: {e}")

# Initialize global alert service
alert_service = AlertService()
