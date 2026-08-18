import streamlit as st
import pandas as pd

# ==========================================
# 1. TARIFF CALCULATION ENGINE
# ==========================================
class ThermalTariffCalculator:
    def __init__(self, capital_cost, actual_equity_pct, pm_cost_pct, initial_spares_claimed,
                 roe_base, debt_rate, shr, fuel_price, fuel_gcv, aux_cons):
        self.capital_cost = capital_cost
        self.actual_equity_pct = actual_equity_pct
        self.pm_cost_pct = pm_cost_pct
        self.initial_spares_claimed = initial_spares_claimed
        self.roe_base = roe_base
        self.debt_rate = debt_rate
        self.shr = shr
        self.fuel_price = fuel_price
        self.fuel_gcv = fuel_gcv
        self.aux_cons = aux_cons

    def run_calculations(self):
        # --- Capital Structure Validation ---
        self.normative_equity_pct = min(self.actual_equity_pct, 30.0)
        self.normative_debt_pct = 100.0 - self.normative_equity_pct
        
        self.normative_equity_val = (self.normative_equity_pct / 100.0) * self.capital_cost
        self.normative_debt_val = (self.normative_debt_pct / 100.0) * self.capital_cost
        
        # --- Initial Spares Check ---
        self.pm_cost = (self.pm_cost_pct / 100.0) * self.capital_cost
        self.max_allowed_spares = 0.04 * self.pm_cost
        self.is_spares_valid = self.initial_spares_claimed <= self.max_allowed_spares
        self.spares_excess = max(0, self.initial_spares_claimed - self.max_allowed_spares)

        # --- Annual Fixed Cost (AFC) ---
        self.return_on_equity = self.normative_equity_val * (self.roe_base / 100.0)
        self.interest_on_debt = self.normative_debt_val * (self.debt_rate / 100.0)
        self.depreciation = self.capital_cost * 0.0528 # Base SLM rate
        
        self.total_afc_base = self.return_on_equity + self.interest_on_debt + self.depreciation

        # --- Energy Charge Rate (ECR) ---
        gross_energy_cost = (self.shr * self.fuel_price) / self.fuel_gcv
        self.ecr = gross_energy_cost / (1 - (self.aux_cons / 100.0))

# ==========================================
# 2. STREAMLIT USER INTERFACE
# ==========================================
st.set_page_config(page_title="CERC 2024 Tariff Engine", page_icon="⚡", layout="wide")

st.title("⚡ CERC 2024 Thermal Power Plant Tariff Calculator")
st.markdown("Determine Annual Fixed Cost (Capacity Charge) and Energy Charge Rate (ECR) per the CERC 2024-29 regulations.")
st.divider()

# --- SIDEBAR INPUTS ---
st.sidebar.header("⚙️ Model Parameters")

st.sidebar.subheader("1. Capital & Spares")
capital_cost = st.sidebar.number_input("Capital Cost (Rs Crores)", min_value=500.0, max_value=20000.0, value=5000.0, step=100.0)
actual_equity_pct = st.sidebar.slider("Actual Equity Deployed (%)", 10.0, 50.0, 30.0, 0.5)
pm_cost_pct = st.sidebar.slider("Plant & Machinery (% of Capital Cost)", 50.0, 95.0, 80.0, 1.0)
initial_spares_claimed = st.sidebar.number_input("Initial Spares Claimed (Rs Crores)", min_value=0.0, max_value=1000.0, value=150.0, step=10.0)

st.sidebar.subheader("2. Financial Rates")
roe_base = st.sidebar.slider("Return on Equity Base Rate (%)", 10.0, 20.0, 15.5, 0.1)
debt_rate = st.sidebar.slider("Debt Interest Rate (%)", 5.0, 15.0, 8.0, 0.1)

st.sidebar.subheader("3. Operational Metrics")
shr = st.sidebar.number_input("Station Heat Rate (kCal/kWh)", min_value=1800.0, max_value=3000.0, value=2375.0, step=5.0)
fuel_price = st.sidebar.number_input("Landed Coal Price (Rs/kg)", min_value=1.0, max_value=10.0, value=3.5, step=0.1)
fuel_gcv = st.sidebar.number_input("Coal GCV (kCal/kg)", min_value=3000.0, max_value=6000.0, value=4000.0, step=50.0)
aux_cons = st.sidebar.slider("Auxiliary Consumption (%)", 2.0, 15.0, 5.25, 0.25)

# --- RUN CALCULATIONS ---
model = ThermalTariffCalculator(
    capital_cost, actual_equity_pct, pm_cost_pct, initial_spares_claimed,
    roe_base, debt_rate, shr, fuel_price, fuel_gcv, aux_cons
)
model.run_calculations()

# --- MAIN DASHBOARD DISPLAY ---
col1, col2 = st.columns([1, 1])

# Column 1: Capital Structure
with col1:
    st.subheader("🏦 Regulatory Capital Validation")
    st.markdown("CERC strictly caps equity at **30%** for tariff determination.")
    
    c1, c2 = st.columns(2)
    c1.metric("Normative Equity", f"{model.normative_equity_pct}%", f"Rs {model.normative_equity_val:,.2f} Cr")
    c2.metric("Normative Debt", f"{model.normative_debt_pct}%", f"Rs {model.normative_debt_val:,.2f} Cr")
    
    st.markdown("#### Initial Spares Check")
    st.markdown("Capped at **4%** of Plant & Machinery cost.")
    st.write(f"**P&M Cost:** Rs {model.pm_cost:,.2f} Cr")
    st.write(f"**Max Allowed Spares:** Rs {model.max_allowed_spares:,.2f} Cr")
    
    if model.is_spares_valid:
        st.success("✅ Claimed Spares are within the regulatory limit.")
    else:
        st.error(f"❌ Claimed Spares exceed the CERC cap by Rs {model.spares_excess:,.2f} Cr.")

# Column 2: Final Tariff Outputs
with col2:
    st.subheader("💰 Tariff Outputs")
    
    st.markdown("#### Annual Fixed Cost (Core Capacity Charge)")
    f1, f2, f3 = st.columns(3)
    f1.metric("Return on Equity", f"Rs {model.return_on_equity:,.2f} Cr")
    f2.metric("Interest on Debt", f"Rs {model.interest_on_debt:,.2f} Cr")
    f3.metric("Depreciation", f"Rs {model.depreciation:,.2f} Cr")
    
    st.info(f"**Total Base AFC:** Rs {model.total_afc_base:,.2f} Cr \n\n *(Excludes normative O&M and Interest on Working Capital)*")
    
    st.markdown("#### Energy Charge Rate (ECR)")
    st.success(f"**Final ECR:** Rs {model.ecr:,.3f} / kWh")

st.divider()
st.caption("Model based on the Central Electricity Regulatory Commission (Terms and Conditions of Tariff) Regulations, 2024.")
