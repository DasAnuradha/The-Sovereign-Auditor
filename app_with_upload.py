import streamlit as st
import re
import pandas as pd
from shield import SecureVault
from storage import HybridStorage
from orchestration import app
from pdf_parser import MultipleBankParser
from batch_processor import BatchTransactionProcessor
from langchain_core.messages import HumanMessage, AIMessage

class FinancialAdvisorApp:
    def __init__(self):
        self.vault = SecureVault()
        self.storage = HybridStorage()
        self.processor = BatchTransactionProcessor(self.vault, self.storage)
        
    def run_streamlit_app(self):
        st.set_page_config(page_title="Secure Financial Advisor", layout="wide")
        st.title("🛡️ Privacy-First Financial Advisor")
        
        # Sidebar for PDF upload
        with st.sidebar:
            st.header("📄 Upload Bank Statement")
            uploaded_file = st.file_uploader("Choose PDF file", type=['pdf'])
            
            if uploaded_file:
                if st.button("🚀 Process Statement"):
                    with st.spinner("Analyzing PDF securely..."):
                        transactions = MultipleBankParser.parse(uploaded_file)
                        
                        if not transactions:
                            st.error("No transactions found. Check the PDF format.")
                        else:
                            ref_ids = self.processor.process_batch(transactions)
                            st.session_state['ref_ids'] = ref_ids
                            st.success(f"✅ Successfully processed {len(ref_ids)} transactions!")
                            
                            # Show data preview
                            st.subheader("Data Preview (Secure)")
                            df = self.storage.get_all_for_debug(ref_ids)
                            st.dataframe(df)
                            
                            # Show statistics
                            st.subheader("📊 Statistics")
                            if not df.empty:
                                expenses = df[df['is_surplus'] == False]
                                income = df[df['is_surplus'] == True]
                                
                                col1, col2, col3 = st.columns(3)
                                with col1:
                                    st.metric("Total Transactions", len(df))
                                with col2:
                                    st.metric("Total Income", f"${income['amount'].sum():,.2f}" if not income.empty else "$0")
                                with col3:
                                    st.metric("Total Expenses", f"${expenses['amount'].sum():,.2f}" if not expenses.empty else "$0")
                                
                                # Debug info - expandable
                                with st.expander("🔧 Debug: Data being sent to AI"):
                                    st.json({
                                        "total_transactions": len(df),
                                        "total_income": float(income['amount'].sum()) if not income.empty else 0,
                                        "total_expenses": float(expenses['amount'].sum()) if not expenses.empty else 0,
                                        "balance": float(df.iloc[-1]['balance']) if not df.empty else 0,
                                        "fuel_count": len(expenses[expenses['category'].str.contains('Fuel', case=False, na=False)]) if not expenses.empty else 0,
                                    })

        # Main Chat Interface
        st.header("💬 Ask Your Financial Advisor")

        if "messages" not in st.session_state:
            st.session_state.messages = []

        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        query = st.chat_input("Ask a question about your spending, balance, or strategy...")
        
        if query:
            if 'ref_ids' not in st.session_state:
                st.warning("Please upload and process a bank statement first using the sidebar.")
            else:
                st.session_state.messages.append({"role": "user", "content": query})
                
                with st.chat_message("user"):
                    st.markdown(query)

                with st.chat_message("assistant"):
                    with st.spinner("Analyzing your financial data..."):
                        response = self.process_query(query)
                        st.markdown(response)
                
                st.session_state.messages.append({"role": "assistant", "content": response})

    def process_query(self, query: str) -> str:
        state = {
            "messages": [HumanMessage(content=query)],
            "ref_ids": st.session_state['ref_ids'],
            "surplus": 0.0,
            "current_balance": 0.0,
            "recent_transactions": "",
            "category_breakdown": "",
            "transaction_stats": "",
            "strategy_context": "",
            "final_projection": 0.0
        }
        
        try:
            result = app.invoke(state)
            
            full_response = ""
            for msg in result['messages']:
                if isinstance(msg, AIMessage):
                    clean_text = re.sub(r'<think>.*?</think>', '', msg.content, flags=re.DOTALL).strip()
                    if clean_text:
                        full_response = clean_text
            
            return full_response if full_response else "I've analyzed your data. Please ask a specific question about your finances."
        
        except Exception as e:
            return f"An error occurred while processing your query: {str(e)}"

def main():
    advisor = FinancialAdvisorApp()
    advisor.run_streamlit_app()

if __name__ == "__main__":
    main()