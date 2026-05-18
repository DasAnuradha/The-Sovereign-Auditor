import duckdb
from typing import List
import lancedb
import os
from shield import TransactionMetadata
import pandas as pd

class HybridStorage:
    def __init__(self):
        self.duck_conn = duckdb.connect('analytical.duckdb')
        
        # Check if table exists and has correct schema
        self.duck_conn.execute("""
            CREATE TABLE IF NOT EXISTS structured_transactions (
                ref_id VARCHAR, 
                date VARCHAR, 
                amount DOUBLE, 
                category VARCHAR, 
                is_surplus BOOLEAN, 
                balance DOUBLE
            )
        """)
        
        # Drop description column if it exists (to avoid schema mismatch)
        try:
            self.duck_conn.execute("ALTER TABLE structured_transactions DROP COLUMN description")
        except:
            pass  # Column doesn't exist, that's fine
        
        if not os.path.exists("./lancedb_store"):
            os.makedirs("./lancedb_store")
        self.lance_db = lancedb.connect("./lancedb_store")
        
        if "investment_rules" not in self.lance_db.table_names():
            self.vector_table = self.lance_db.create_table(
                "investment_rules", 
                data=[{"vector": [0.1]*384, "text": "High surplus allows for index funds.", "type": "agg"}]
            )
        else:
            self.vector_table = self.lance_db.open_table("investment_rules")

    def insert_transaction(self, tx: TransactionMetadata):
        """Insert a transaction with exactly 6 columns"""
        self.duck_conn.execute(
            "INSERT INTO structured_transactions VALUES (?, ?, ?, ?, ?, ?)",
            (tx.ref_id, tx.date, tx.amount, tx.category, tx.is_surplus, tx.balance)
        )

    def get_all_for_debug(self, ref_ids: List[str]) -> pd.DataFrame:
        """Returns a DataFrame of transactions for the UI preview."""
        if not ref_ids:
            return pd.DataFrame()
        
        ids_str = "', '".join(ref_ids)
        return self.duck_conn.execute(f"""
            SELECT date, category, amount, is_surplus, balance 
            FROM structured_transactions 
            WHERE ref_id IN ('{ids_str}')
            ORDER BY date
        """).df()

    def get_net_surplus(self, ref_ids: List[str]) -> float:
        """Calculates the total surplus from the database."""
        if not ref_ids:
            return 0.0
        
        ids_str = "', '".join(ref_ids)
        res = self.duck_conn.execute(f"""
            SELECT SUM(CASE WHEN is_surplus = True THEN amount ELSE -amount END) 
            FROM structured_transactions 
            WHERE ref_id IN ('{ids_str}')
        """).fetchone()
        return float(res[0]) if res and res[0] is not None else 0.0
    
    def get_latest_balance(self, ref_ids: List[str]) -> float:
        """Fetches the balance from the most recent transaction recorded."""
        if not ref_ids:
            return 0.0
    
        ids = "', '".join(ref_ids)
    
        try:
            res = self.duck_conn.execute(f"""
                SELECT balance FROM structured_transactions 
                WHERE ref_id IN ('{ids}') 
                ORDER BY date DESC LIMIT 1
            """).fetchone()
        
            return float(res[0]) if res and res[0] is not None else 0.0
        except Exception as e:
            print(f"Error fetching balance: {e}")
            return 0.0
    
    def get_category_spending(self, ref_ids: List[str]) -> pd.DataFrame:
        """Returns spending breakdown by category."""
        if not ref_ids:
            return pd.DataFrame()
        
        ids = "', '".join(ref_ids)
        try:
            # Get all expenses (is_surplus = False) grouped by category
            result = self.duck_conn.execute(f"""
                SELECT category, SUM(amount) as total_spent, COUNT(*) as transaction_count
                FROM structured_transactions 
                WHERE ref_id IN ('{ids}') AND is_surplus = False
                GROUP BY category
                ORDER BY total_spent DESC
            """).df()
            return result
        except Exception as e:
            print(f"Error getting category spending: {e}")
            return pd.DataFrame()