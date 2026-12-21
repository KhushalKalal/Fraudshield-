# app/api/pdf_upload.py
from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
import pdfplumber
import io
import re
from datetime import datetime
import logging
from typing import List, Dict
import os

router = APIRouter(prefix="/pdf", tags=["pdf-upload"])
logger = logging.getLogger(__name__)

class PhonePePDFParser:
    """
    Enhanced parser for PhonePe transaction statements
    """
    
    async def extract_text_from_pdf(self, file_content: bytes) -> str:
        """Extract text from PDF file"""
        try:
            with pdfplumber.open(io.BytesIO(file_content)) as pdf:
                text = ""
                for page_num, page in enumerate(pdf.pages, 1):
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
                        logger.info(f"Page {page_num} extracted")
                return text
        except Exception as e:
            logger.error(f"PDF extraction error: {e}")
            raise HTTPException(status_code=400, detail=f"Invalid PDF format: {str(e)}")
    
    def parse_phonepe_statement(self, text: str) -> List[Dict]:
        """
        Parse PhonePe statement to extract all transactions
        """
        transactions = []
        
        # Split into lines and process
        lines = text.split('\n')
        
        # Patterns for PhonePe format
        date_pattern = r'([A-Za-z]{3}\s+\d{1,2},\s+\d{4})'
        time_pattern = r'(\d{1,2}:\d{2}\s+[AP]M)'
        amount_pattern = r'[¥₹]\s*([\d,]+\.?\d*)'
        paid_pattern = r'Paid to\s+(.+)'
        received_pattern = r'Received from\s+(.+)'
        txn_id_pattern = r'Transaction ID\s+([A-Z0-9]+)'
        utr_pattern = r'UTR No\.\s+(\d+)'
        card_pattern = r'Paid by\s+([A-Z0-9X]+)'
        
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            
            # Look for date
            date_match = re.search(date_pattern, line)
            
            if date_match:
                date_str = date_match.group(1)
                
                # Look for time in the same line
                time_match = re.search(time_pattern, line)
                time_str = time_match.group(1) if time_match else "12:00 AM"
                
                # Initialize transaction
                transaction = {
                    'date': date_str,
                    'time': time_str,
                    'amount': 0,
                    'type': 'DEBIT',
                    'merchant_name': 'Unknown',
                    'transaction_id': '',
                    'utr': '',
                    'card_last_four': '',
                    'timestamp': self._combine_datetime(date_str, time_str)
                }
                
                # Collect all related lines (up to 10 lines)
                related_text = line
                j = i + 1
                lines_collected = 1
                
                while j < len(lines) and lines_collected < 8:
                    next_line = lines[j].strip()
                    if next_line and not re.search(date_pattern, next_line):
                        related_text += " " + next_line
                        lines_collected += 1
                    else:
                        break
                    j += 1
                
                # Clean up the text
                related_text = re.sub(r'<[^>]+>', ' ', related_text)
                related_text = re.sub(r'\s+', ' ', related_text)
                
                logger.info(f"Processing: {related_text[:200]}")
                
                # Determine transaction type
                if 'CREDIT' in related_text:
                    transaction['type'] = 'CREDIT'
                
                # Extract merchant/sender name
                paid_match = re.search(paid_pattern, related_text)
                if paid_match:
                    transaction['merchant_name'] = paid_match.group(1).strip()
                
                received_match = re.search(received_pattern, related_text)
                if received_match:
                    transaction['merchant_name'] = received_match.group(1).strip()
                
                # Extract amount
                amount_match = re.search(amount_pattern, related_text)
                if amount_match:
                    try:
                        amount_str = amount_match.group(1).replace(',', '')
                        transaction['amount'] = float(amount_str)
                        logger.info(f"Found amount: {transaction['amount']}")
                    except:
                        pass
                
                # Extract transaction ID
                txn_match = re.search(txn_id_pattern, related_text)
                if txn_match:
                    transaction['transaction_id'] = txn_match.group(1)
                
                # Extract UTR
                utr_match = re.search(utr_pattern, related_text)
                if utr_match:
                    transaction['utr'] = utr_match.group(1)
                
                # Extract card info
                card_match = re.search(card_pattern, related_text)
                if card_match:
                    transaction['card_last_four'] = card_match.group(1)
                
                # Only add if we have a valid amount
                if transaction['amount'] > 0:
                    transactions.append(transaction)
                    logger.info(f"✅ Added: {transaction['merchant_name']} - ₹{transaction['amount']} on {transaction['date']}")
                
                i = j
            else:
                i += 1
        
        logger.info(f"Total transactions found: {len(transactions)}")
        return transactions
    
    def _combine_datetime(self, date_str: str, time_str: str) -> str:
        """Combine date and time strings to ISO format"""
        try:
            date_str = date_str.strip()
            time_str = time_str.strip()
            
            date_part = datetime.strptime(date_str, "%b %d, %Y")
            time_part = datetime.strptime(time_str, "%I:%M %p")
            
            combined = datetime(
                date_part.year, date_part.month, date_part.day,
                time_part.hour, time_part.minute
            )
            return combined.isoformat()
        except Exception as e:
            logger.error(f"Date parsing error: {e} - Date: '{date_str}', Time: '{time_str}'")
            return datetime.now().isoformat()

# Initialize parser
parser = PhonePePDFParser()

def analyze_transaction_risk(transaction):
    """Analyze transaction for fraud risk"""
    risk_score = 0
    risk_factors = []
    
    amount = transaction['amount']
    merchant = transaction['merchant_name'].lower()
    
    # Amount-based risk
    if amount > 5000:
        risk_score += 0.3
        risk_factors.append("High amount")
    elif amount > 2000:
        risk_score += 0.1
        risk_factors.append("Moderate amount")
    
    # Round number detection (common in fraud)
    if amount % 1000 == 0 and amount > 1000:
        risk_score += 0.1
        risk_factors.append("Round amount")
    
    # Suspicious keywords in merchant name
    suspicious_keywords = ['crypto', 'bitcoin', 'casino', 'bet', 'gambling', 'foreign']
    for keyword in suspicious_keywords:
        if keyword in merchant:
            risk_score += 0.3
            risk_factors.append("Suspicious merchant")
            break
    
    # Time-based risk (extract hour from timestamp)
    try:
        timestamp = transaction['timestamp']
        hour = int(timestamp.split('T')[1].split(':')[0])
        if hour < 6 or hour > 23:
            risk_score += 0.2
            risk_factors.append("Unusual time")
    except:
        pass
    
    # Determine risk level
    if risk_score < 0.2:
        risk_level = 'LOW'
        is_fraud = False
        explanation = "Normal transaction"
    elif risk_score < 0.4:
        risk_level = 'MEDIUM'
        is_fraud = False
        explanation = "Minor concerns"
    elif risk_score < 0.6:
        risk_level = 'HIGH'
        is_fraud = True
        explanation = "Suspicious transaction"
    else:
        risk_level = 'CRITICAL'
        is_fraud = True
        explanation = "High risk transaction"
    
    return {
        'is_fraud': is_fraud,
        'risk_level': risk_level,
        'probability': min(risk_score, 0.95),
        'explanation': explanation,
        'risk_factors': risk_factors
    }

@router.post("/analyze")
async def analyze_transaction_pdf(
    file: UploadFile = File(...),
    user_id: str = "USER_TEST_002"
):
    """
    Upload PDF and get fraud analysis for all transactions
    """
    try:
        logger.info(f"🔍 Analyzing PDF: {file.filename}")
        
        # Read and parse PDF
        content = await file.read()
        text = await parser.extract_text_from_pdf(content)
        
        # Parse transactions
        transactions = parser.parse_phonepe_statement(text)
        
        if not transactions:
            return JSONResponse({
                "success": False,
                "message": "No transactions found in PDF."
            })
        
        # Analyze each transaction
        results = []
        fraud_count = 0
        total_amount = 0
        total_debit = 0
        total_credit = 0
        
        for txn in transactions:
            analysis = analyze_transaction_risk(txn)
            
            results.append({
                "transaction": {
                    "merchant_name": txn['merchant_name'],
                    "amount": txn['amount'],
                    "date": txn.get('date', ''),
                    "time": txn.get('time', ''),
                    "type": txn.get('type', 'DEBIT'),
                    "transaction_id": txn.get('transaction_id', ''),
                    "utr": txn.get('utr', '')
                },
                "analysis": {
                    "is_fraud": analysis['is_fraud'],
                    "risk_level": analysis['risk_level'],
                    "probability": analysis['probability'],
                    "explanation": analysis['explanation']
                }
            })
            
            if analysis['is_fraud']:
                fraud_count += 1
            total_amount += txn['amount']
            
            if txn.get('type') == 'DEBIT':
                total_debit += txn['amount']
            else:
                total_credit += txn['amount']
        
        # Calculate risk distribution
        risk_dist = {
            "LOW": sum(1 for r in results if r['analysis']['risk_level'] == 'LOW'),
            "MEDIUM": sum(1 for r in results if r['analysis']['risk_level'] == 'MEDIUM'),
            "HIGH": sum(1 for r in results if r['analysis']['risk_level'] == 'HIGH'),
            "CRITICAL": sum(1 for r in results if r['analysis']['risk_level'] == 'CRITICAL')
        }
        
        # Summary
        summary = {
            "total_transactions": len(results),
            "fraud_detected": fraud_count,
            "fraud_rate": (fraud_count / len(results) * 100) if results else 0,
            "total_amount": total_amount,
            "total_debit": total_debit,
            "total_credit": total_credit,
            "risk_distribution": risk_dist,
            "source": "PhonePe Statement"
        }
        
        response = JSONResponse({
            "success": True,
            "filename": file.filename,
            "summary": summary,
            "detailed_results": results
        })
        
        response.headers["Access-Control-Allow-Origin"] = "*"
        logger.info(f"✅ Analysis complete: {len(results)} transactions")
        return response
        
    except Exception as e:
        logger.error(f"Analysis error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/upload")
async def upload_transaction_pdf(
    file: UploadFile = File(...),
    user_id: str = "USER_TEST_002"
):
    """
    Upload a PDF containing PhonePe transactions and extract data
    """
    try:
        logger.info(f"📄 Processing PDF: {file.filename}")
        
        if not file.filename.endswith('.pdf'):
            raise HTTPException(status_code=400, detail="Only PDF files are allowed")
        
        content = await file.read()
        text = await parser.extract_text_from_pdf(content)
        
        transactions = parser.parse_phonepe_statement(text)
        
        if not transactions:
            return JSONResponse({
                "success": False,
                "message": "No transactions found in PDF."
            })
        
        response = JSONResponse({
            "success": True,
            "filename": file.filename,
            "source": "PhonePe",
            "transaction_count": len(transactions),
            "transactions": transactions[:20],
            "message": f"Successfully extracted {len(transactions)} transactions"
        })
        
        response.headers["Access-Control-Allow-Origin"] = "*"
        return response
        
    except Exception as e:
        logger.error(f"PDF processing error: {e}")
        raise HTTPException(status_code=500, detail=str(e))



        