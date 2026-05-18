import pdfplumber
import re
from typing import List, Dict, Any
from datetime import datetime

class BankStatementParser:
    def __init__(self, pdf_source: Any):
        self.pdf_source = pdf_source
        
    def _convert_amount(self, amount_str: str) -> float:
        """Convert amount string with currency symbols to float"""
        # Remove currency symbols and commas
        cleaned = re.sub(r'[¥$,]', '', amount_str.strip())
        return float(cleaned)

    def _get_category_and_type(self, description: str) -> tuple:
        """Determines if transaction is Credit/Debit and assigns a Category."""
        desc = description.lower().strip()
        
        # Check for Credit (Income)
        if 'salary' in desc or 'credit' in desc or 'interest' in desc:
            if 'salary' in desc:
                return 'Salary', 'credit'
            elif 'interest' in desc:
                return 'Investment Income', 'credit'
            else:
                return 'Other Income', 'credit'
        
        # Check for Debit (Expenses) with better matching
        category_rules = [
            ('fuel', 'Transport & Fuel'),
            ('grocery', 'Groceries'),
            ('atm', 'Cash Withdrawal'),
            ('withdrawal', 'Cash Withdrawal'),
            ('insurance', 'Insurance'),
            ('electricity', 'Utilities'),
            ('mobile recharge', 'Utilities'),
            ('recharge', 'Utilities'),
            ('shopping', 'Shopping'),
            ('amazon', 'Shopping'),
            ('flipkart', 'Shopping'),
            ('online shopping', 'Shopping'),
            ('restaurant', 'Dining'),
            ('food', 'Dining'),
            ('upi transfer', 'Transfer'),
            ('transfer', 'Transfer')
        ]
        
        for keyword, category in category_rules:
            if keyword in desc:
                return category, 'debit'
        
        return 'Other Expenses', 'debit'

    def parse_generic(self) -> List[Dict]:
        transactions = []
        
        with pdfplumber.open(self.pdf_source) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if not text: 
                    continue
                
                # Split into lines and process
                lines = text.split('\n')
                
                for line in lines:
                    # Pattern for your specific PDF format: Date | Description | Debit | Credit | Balance
                    # Matches patterns like "01-Mar-2026 Fuel Payment 9,236 40,764"
                    pattern = r'(\d{2}-[A-Za-z]{3}-\d{4})\s+(.*?)\s+([\d,]+)\s+([\d,]+)$'
                    match = re.search(pattern, line)
                    
                    if match:
                        date_str, desc, amount1, amount2 = match.groups()
                        
                        # Determine which column is debit vs credit
                        # In your PDF, sometimes it's Debit|Credit, sometimes just amounts
                        desc_lower = desc.lower()
                        
                        if 'salary' in desc_lower or 'credit' in desc_lower or 'interest' in desc_lower:
                            # This is a credit transaction
                            amount = self._convert_amount(amount2)
                            tx_type = 'credit'
                        else:
                            # This is a debit transaction
                            amount = self._convert_amount(amount1)
                            tx_type = 'debit'
                        
                        category, tx_type_final = self._get_category_and_type(desc)
                        if tx_type_final:
                            tx_type = tx_type_final
                        
                        # Extract balance (last number in the line)
                        balance_match = re.search(r'([\d,]+)\s*$', line)
                        balance = self._convert_amount(balance_match.group(1)) if balance_match else 0
                        
                        transactions.append({
                            "account_num": "XXXX5678",
                            "user_name": "Alex Sharma",
                            "date": self._convert_date_format(date_str),
                            "amount": amount,
                            "type": tx_type,
                            "category": category,
                            "description": desc.strip(),
                            "balance": balance
                        })
                    else:
                        # Try alternative pattern for lines with different format
                        alt_pattern = r'(\d{2}-[A-Za-z]{3}-\d{4})\s+(.*?)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)'
                        alt_match = re.search(alt_pattern, line)
                        if alt_match:
                            date_str, desc, debit, credit, balance = alt_match.groups()
                            if credit and int(credit.replace(',', '')) > 0:
                                amount = self._convert_amount(credit)
                                tx_type = 'credit'
                            else:
                                amount = self._convert_amount(debit)
                                tx_type = 'debit'
                            
                            category, _ = self._get_category_and_type(desc)
                            
                            transactions.append({
                                "account_num": "XXXX5678",
                                "user_name": "Alex Sharma",
                                "date": self._convert_date_format(date_str),
                                "amount": amount,
                                "type": tx_type,
                                "category": category,
                                "description": desc.strip(),
                                "balance": self._convert_amount(balance)
                            })
        
        print(f"✅ Parsed {len(transactions)} transactions")
        return transactions
    
    def _convert_date_format(self, date_str: str) -> str:
        try:
            return datetime.strptime(date_str.strip(), '%d-%b-%Y').strftime('%Y-%m-%d')
        except:
            return date_str


class MultipleBankParser:
    @staticmethod
    def parse(pdf_source: Any) -> List[Dict]:
        return BankStatementParser(pdf_source).parse_generic()