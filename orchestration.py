from typing import TypedDict, Annotated, List
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langchain_core.messages import AIMessage, HumanMessage, AnyMessage
from langchain_ollama import ChatOllama
from storage import HybridStorage
import pandas as pd
import re

local_llm = ChatOllama(model="gemma2:2b", temperature=0.1)

class AgentState(TypedDict):
    messages: Annotated[List[AnyMessage], add_messages]
    ref_ids: List[str]
    surplus: float
    current_balance: float
    recent_transactions: str
    category_breakdown: str
    transaction_stats: str
    strategy_context: str
    final_projection: float

def analytics_node(state: AgentState):
    storage = HybridStorage()
    
    ref_ids = state.get('ref_ids', [])
    
    # Get full transaction data
    df = storage.get_all_for_debug(ref_ids)
    
    if df.empty:
        return {
            "surplus": 0.0,
            "current_balance": 0.0,
            "recent_transactions": "No data",
            "category_breakdown": "No data",
            "transaction_stats": "No data",
            "messages": [AIMessage(content="<think>No transaction data found</think>")]
        }
    
    # Calculate surplus
    net_val = storage.get_net_surplus(ref_ids)
    
    # Get latest balance
    balance = storage.get_latest_balance(ref_ids)
    
    # Create detailed category breakdown for expenses
    expenses_df = df[df['is_surplus'] == False].copy()
    income_df = df[df['is_surplus'] == True].copy()
    
    # Prepare comprehensive statistics
    stats = {
        'total_income': income_df['amount'].sum() if not income_df.empty else 0,
        'total_expenses': expenses_df['amount'].sum() if not expenses_df.empty else 0,
        'transaction_count': len(df),
        'expense_count': len(expenses_df),
        'income_count': len(income_df),
        'balance': balance,
        'surplus': net_val
    }
    
    # Category analysis
    category_data = {}
    if not expenses_df.empty:
        category_totals = expenses_df.groupby('category')['amount'].sum().sort_values(ascending=False)
        category_counts = expenses_df.groupby('category').size()
        
        # Store all category data in a dictionary for easy lookup
        for cat in category_totals.index:
            category_data[cat] = {
                'total': category_totals[cat],
                'count': category_counts[cat]
            }
        
        # Build detailed stats string
        category_stats = []
        for cat in category_totals.index:
            category_stats.append(f"{cat}: ${category_totals[cat]:,.2f} ({category_counts[cat]} transactions)")
        
        category_breakdown_str = "\n".join(category_stats)
        top_category = category_totals.index[0] if len(category_totals) > 0 else "None"
        top_category_amount = category_totals.iloc[0] if len(category_totals) > 0 else 0
        
        # Specific category lookups
        fuel_total = category_data.get('Transport & Fuel', {}).get('total', 0)
        fuel_count = category_data.get('Transport & Fuel', {}).get('count', 0)
        
        shopping_total = category_data.get('Shopping', {}).get('total', 0)
        shopping_count = category_data.get('Shopping', {}).get('count', 0)
        
        groceries_total = category_data.get('Groceries', {}).get('total', 0)
        groceries_count = category_data.get('Groceries', {}).get('count', 0)
        
        utilities_total = category_data.get('Utilities', {}).get('total', 0)
        utilities_count = category_data.get('Utilities', {}).get('count', 0)
        
        atm_total = category_data.get('Cash Withdrawal', {}).get('total', 0)
        atm_count = category_data.get('Cash Withdrawal', {}).get('count', 0)
        
        dining_total = category_data.get('Dining', {}).get('total', 0)
        dining_count = category_data.get('Dining', {}).get('count', 0)
        
    else:
        category_breakdown_str = "No expenses found"
        top_category = "None"
        top_category_amount = 0
        fuel_count = fuel_total = 0
        shopping_count = shopping_total = 0
        groceries_count = groceries_total = 0
        utilities_count = utilities_total = 0
        atm_count = atm_total = 0
        dining_count = dining_total = 0
    
    # Build comprehensive transaction stats as a dictionary for easy access
    transaction_data = {
        "total_transactions": stats['transaction_count'],
        "income_count": stats['income_count'],
        "total_income": stats['total_income'],
        "expense_count": stats['expense_count'],
        "total_expenses": stats['total_expenses'],
        "current_balance": stats['balance'],
        "net_surplus": stats['surplus'],
        "top_category": top_category,
        "top_category_amount": top_category_amount,
        "fuel": {"count": fuel_count, "total": fuel_total},
        "shopping": {"count": shopping_count, "total": shopping_total},
        "groceries": {"count": groceries_count, "total": groceries_total},
        "utilities": {"count": utilities_count, "total": utilities_total},
        "atm": {"count": atm_count, "total": atm_total},
        "dining": {"count": dining_count, "total": dining_total},
        "category_breakdown": category_breakdown_str
    }
    
    recent = df.tail(10).to_string() if not df.empty else "No transactions"
    
    return {
        "surplus": stats['surplus'],
        "current_balance": stats['balance'],
        "recent_transactions": recent,
        "category_breakdown": f"SPENDING BY CATEGORY:\n{category_breakdown_str}\n\nTop Category: {top_category} (${top_category_amount:,.2f})",
        "transaction_stats": str(transaction_data),  # Store as string but we'll parse it
        "messages": [AIMessage(content=f"<think>Data Loaded: Balance ${stats['balance']:,.2f}, Transaction count: {stats['transaction_count']}</think>")]
    }

def advisor_node(state: AgentState):
    """Generate response based on actual data analysis - Programmatic handling"""
    
    user_query = state['messages'][-1].content.lower().strip()
    transaction_stats_str = state.get('transaction_stats', '{}')
    
    # Parse the transaction data back to dictionary
    try:
        # Clean up the string to make it evaluable
        transaction_stats_str = transaction_stats_str.replace("'", '"')
        transaction_data = eval(transaction_stats_str)
    except:
        transaction_data = {}
    
    balance = state.get('current_balance', 0.0)
    
    # Programmatically answer specific question types
    response = ""
    
    # Question 1: Balance questions
    if any(word in user_query for word in ['balance', 'final balance', 'current balance', 'closing balance']):
        response = f"Your current closing balance is **${balance:,.2f}**."
    
    # Question 2: Total transactions
    elif any(word in user_query for word in ['total transactions', 'how many transactions', 'transaction count']):
        total = transaction_data.get('total_transactions', 0)
        response = f"You have **{total}** total transactions processed."
    
    # Question 3: Shopping category spending
    elif 'shopping' in user_query and any(word in user_query for word in ['total amount', 'how much', 'spent']):
        shopping_total = transaction_data.get('shopping', {}).get('total', 0)
        shopping_count = transaction_data.get('shopping', {}).get('count', 0)
        response = f"You spent **${shopping_total:,.2f}** on Shopping across **{shopping_count}** transactions."
    
    # Question 4: Fuel category
    elif 'fuel' in user_query:
        if any(word in user_query for word in ['total', 'how much', 'cost']):
            fuel_total = transaction_data.get('fuel', {}).get('total', 0)
            response = f"Total fuel cost is **${fuel_total:,.2f}**."
        elif any(word in user_query for word in ['how many times', 'count', 'number of']):
            fuel_count = transaction_data.get('fuel', {}).get('count', 0)
            response = f"You made **{fuel_count}** fuel payments."
        else:
            fuel_count = transaction_data.get('fuel', {}).get('count', 0)
            fuel_total = transaction_data.get('fuel', {}).get('total', 0)
            response = f"You made **{fuel_count}** fuel payments totaling **${fuel_total:,.2f}**."
    
    # Question 5: Top spending category
    elif any(word in user_query for word in ['top category', 'most on', 'highest spending', 'spent the most']):
        top_category = transaction_data.get('top_category', 'Unknown')
        top_amount = transaction_data.get('top_category_amount', 0)
        response = f"Your top spending category is **{top_category}** with **${top_amount:,.2f}**."
    
    # Question 6: Category breakdown
    elif any(word in user_query for word in ['breakdown', 'categories', 'spending by category']):
        breakdown = transaction_data.get('category_breakdown', 'No breakdown available')
        response = f"Here's your spending breakdown:\n{breakdown}"
    
    # Question 7: Specific category spending (general)
    elif any(word in user_query for word in ['groceries', 'grocery']):
        groceries_total = transaction_data.get('groceries', {}).get('total', 0)
        response = f"You spent **${groceries_total:,.2f}** on Groceries."
    
    elif 'utilities' in user_query:
        utilities_total = transaction_data.get('utilities', {}).get('total', 0)
        response = f"You spent **${utilities_total:,.2f}** on Utilities."
    
    elif 'atm' in user_query or 'withdrawal' in user_query:
        atm_total = transaction_data.get('atm', {}).get('total', 0)
        atm_count = transaction_data.get('atm', {}).get('count', 0)
        response = f"You made **{atm_count}** ATM withdrawals totaling **${atm_total:,.2f}**."
    
    elif 'dining' in user_query or 'restaurant' in user_query:
        dining_total = transaction_data.get('dining', {}).get('total', 0)
        response = f"You spent **${dining_total:,.2f}** on Dining/Restaurants."
    
    # Question 8: Income questions
    elif any(word in user_query for word in ['income', 'salary', 'earned']):
        total_income = transaction_data.get('total_income', 0)
        income_count = transaction_data.get('income_count', 0)
        response = f"Your total income is **${total_income:,.2f}** from **{income_count}** transactions."
    
    # Question 9: Surplus/Savings
    elif any(word in user_query for word in ['surplus', 'savings', 'net', 'profit']):
        surplus = transaction_data.get('net_surplus', 0)
        response = f"Your net surplus (income minus expenses) is **${surplus:,.2f}**."
    
    # Question 10: Income vs Expenses
    elif 'income vs expenses' in user_query or 'compare' in user_query:
        total_income = transaction_data.get('total_income', 0)
        total_expenses = transaction_data.get('total_expenses', 0)
        response = f"Income: **${total_income:,.2f}** vs Expenses: **${total_expenses:,.2f}**"
    
    # Default: Use LLM for complex questions
    else:
        context_prompt = f"""
Answer this question using ONLY this data: {transaction_data}

Question: {user_query}

Give a short, direct answer using the numbers provided.
"""
        llm_response = local_llm.invoke(context_prompt)
        response = llm_response.content
    
    return {"messages": [AIMessage(content=response)]}

# Create the workflow
workflow = StateGraph(AgentState)
workflow.add_node("analytics", analytics_node)
workflow.add_node("advisor", advisor_node)
workflow.set_entry_point("analytics")
workflow.add_edge("analytics", "advisor")
workflow.add_edge("advisor", END)
app = workflow.compile()