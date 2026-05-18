from typing import List, Dict
from shield import SecureVault, process_raw_transaction
from storage import HybridStorage

class BatchTransactionProcessor:
    def __init__(self, vault: SecureVault, storage: HybridStorage):
        self.vault = vault
        self.storage = storage
        self.processed_refs = []
    
    def process_batch(self, transactions: List[Dict]) -> List[str]:
        for tx in transactions:
            try:
                clean_tx = process_raw_transaction(tx, self.vault)
                self.storage.insert_transaction(clean_tx)
                self.processed_refs.append(clean_tx.ref_id)
            except Exception as e:
                print(f"Error: {e}")
        return self.processed_refs
    
    def get_summary(self) -> Dict:
        # FIX: Query DuckDB for actual totals
        ids = "', '".join(self.processed_refs)
        income = self.storage.duck_conn.execute(f"SELECT SUM(amount) FROM structured_transactions WHERE ref_id IN ('{ids}') AND is_surplus = True").fetchone()[0] or 0
        expense = self.storage.duck_conn.execute(f"SELECT SUM(amount) FROM structured_transactions WHERE ref_id IN ('{ids}') AND is_surplus = False").fetchone()[0] or 0
        
        return {
            "total_transactions": len(self.processed_refs),
            "total_income": round(income, 2),
            "total_expenses": round(expense, 2),
            "net_savings": round(income - expense, 2)
        }