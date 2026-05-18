import sqlite3
import uuid
from pydantic import BaseModel, Field

class TransactionMetadata(BaseModel):
    ref_id: str
    date: str
    amount: float
    category: str
    is_surplus: bool
    balance: float

class SecureVault:
    def __init__(self, db_path="secure_vault.db"):
        self.conn = sqlite3.connect(db_path)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS pii_mapping (
                ref_id TEXT PRIMARY KEY,
                real_account TEXT,
                real_name TEXT
            )
        """)
        self.conn.commit()

    def store_and_mask_pii(self, account: str, name: str) -> str:
        ref_id = f"REF_{uuid.uuid4().hex[:6]}"
        self.conn.execute(
            "INSERT INTO pii_mapping VALUES (?, ?, ?)", (ref_id, account, name)
        )
        self.conn.commit()
        return ref_id

def process_raw_transaction(raw_data: dict, vault: SecureVault) -> TransactionMetadata:
    # Mask PII
    safe_id = vault.store_and_mask_pii(raw_data['account_num'], raw_data['user_name'])

    return TransactionMetadata(
        ref_id=safe_id,
        date=raw_data['date'],
        amount=raw_data['amount'],
        category=raw_data['category'],
        is_surplus=(raw_data['type'] == 'credit'),
        balance=raw_data['balance']
    )