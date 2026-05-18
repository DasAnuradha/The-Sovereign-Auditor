from langchain.tools import tool
import duckdb
import lancedb
from storage import HybridStorage

@tool
def calculate_surplus(ref_id: str) -> float:
    """SQL Tool: Calculates the total surplus for a given reference ID using DuckDB."""
    # conn = duckdb.connect('analytical.duckdb')
    # result = conn.execute(
    #     "SELECT SUM(amount) FROM structured_transactions WHERE ref_id = ? AND is_surplus = TRUE", 
    #     (ref_id,)
    # ).fetchone()
    # return result[0] if result and result[0] else 0.0

    storage = HybridStorage()
    # If your ref_id is a list in session state, pass the whole list
    return storage.get_net_surplus([ref_id])

@tool
def project_wealth(principal: float, monthly_contribution: float, annual_rate: float, years: int) -> float:
    """Math Engine Tool: Deterministically calculates compound interest."""
    months = years * 12
    monthly_rate = annual_rate / 12
    future_value = principal * ((1 + monthly_rate) ** months)
    
    if monthly_rate > 0:
        future_value += monthly_contribution * (((1 + monthly_rate) ** months - 1) / monthly_rate)
        
    return round(future_value, 2)

@tool
def search_investment_rules(query: str) -> str:
    """Vector Tool: Searches LanceDB for relevant tax and investment rules."""
    db = lancedb.connect("./lancedb_store")
    table = db.open_table("investment_rules")
    # Mocking vector search for simplicity
    results = table.search([0.1, 0.2]).limit(1).to_pandas()
    return results['text'].iloc[0] if not results.empty else "No specific rules found."

# Export the functions directly (not as tools)
calculate_surplus_func = calculate_surplus
project_wealth_func = project_wealth
search_investment_rules_func = search_investment_rules