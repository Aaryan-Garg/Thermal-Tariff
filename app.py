import streamlit as st

# ==========================================
# 1. TARIFF CALCULATION ENGINE
# ==========================================
class ThermalTariffCalculator:
    def __init__(self, installed_capacity, napaf, capital_cost, actual_equity_pct, pm_cost_pct, initial_spares_claimed,
                 roe_base, debt_rate, om_norm, shr, fuel_price, fuel_gcv, aux_cons):
        # New Inputs for Generation Capacity
        self.ic_mw = installed_capacity
        self.napaf = napaf
        
        self.capital_cost = capital_cost
        self.actual_equity_pct = actual_equity_pct
        self.pm_cost_pct = pm_cost_pct
        self.initial_spares_claimed = initial_spares_claimed
        
        self.roe_base = roe_base
        self.debt_rate = debt_rate
        self.om_norm = om_norm # O&M Expenses in Rs Lakh/MW
        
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

        # --- Annual Fixed Cost (AFC) Calculation ---
        self.return_on_equity = self.normative_equity_val * (self.roe_base / 100.0)
        self.interest_on_debt = self.normative_debt_val * (self.debt_rate / 100.0)
        self.depreciation = self.capital_cost * 0.0528 # Base SLM rate
        self.om_expenses_cr = (self.ic_mw * self.om_norm) / 100.0 # Converted from Lakh to Cr
        
        # Total AFC (excluding Interest on Working Capital for simplicity)
        self.total_afc_cr = self.return_on_equity + self.interest_on_debt + self.depreciation + self.om_expenses_cr

        # --- Generation Calculation (kWh) ---
        # Hours in a year = 8760
        gross_gen_kwh = self.ic_mw * 1000 * 8760 * (self.napaf / 100.0)
        self.ex_bus_gen_kwh = gross_gen_kwh * (1.0 - (self.aux_cons / 100.0))

        # --- Per Unit Charge Calculations (Rs/kWh) ---
        # Convert AFC from Rs Crores to Rs (multiply by 10,000,000) and divide by generation
        self.capacity_charge_kwh = (self.total_afc_cr * 10000000) / self.ex_bus_gen_kwh

        # Energy Charge Rate (ECR)
        gross_energy_cost = (self.shr * self.fuel_price) / self.fuel_gcv
        self.ecr_kwh = gross_energy_cost / (1 - (self.aux_cons / 100.0))

        # Total Tariff
        self.total_tariff_kwh = self.capacity_charge_kwh + self.ecr_kwh

# ==========================================
# 2. STREAMLIT USER INTERFACE
# ==========================================
st.set_page_config(page_title="CERC 2024 Tariff Engine", page_icon="⚡", layout="wide")

st.title("⚡ CERC 2024 Thermal Power Plant Tariff Calculator")
st.markdown("Determine Annual Fixed Cost, Capacity Charge, Energy Charge Rate, and Total Tariff.")
st.divider()

# --- SIDEBAR INPUTS ---
st.sidebar.header("⚙️ Model Parameters")

st.sidebar.subheader("1. Plant Specifications")
ic_mw = st.sidebar.number_input("Installed Capacity (MW)", min_value=100.0, max_value=5000.0, value=500.0, step=50.0)
napaf = st.sidebar.slider("Target Availability (NAPAF %)", 50.0, 100.0, 85.0, 1.0)

st.sidebar.subheader("2. Capital & Spares")
capital_cost = st.sidebar.number_input("Capital Cost (Rs Crores)", min_value=500.0, max_value=20000.0, value=3500.0, step=100.0)
actual_equity_pct = st.sidebar.slider("Actual Equity Deployed (%)", 10.0, 50.0, 30.0, 0.5)
pm_cost_pct = st.sidebar.slider("Plant & Machinery (% of Capital Cost)", 50.0, 95.0, 80.0, 1.0)
initial_spares_claimed = st.sidebar.number_input("Initial Spares Claimed (Rs Cr)", min_value=0.0, max_value=1000.0, value=100.0, step=10.0)

st.sidebar.subheader("3. Financial Rates")
roe_base = st.sidebar.slider("Return on Equity Base Rate (%)", 10.0, 20.0, 15.5, 0.1)
debt_rate = st.sidebar.slider("Debt Interest Rate (%)", 5.0, 15.0, 8.0, 0.1)
om_norm = st.sidebar.number_input("O&M Norm (Rs Lakh/MW)", min_value=10.0, max_value=60.0, value=27.17, step=1.0)

st.sidebar.subheader("4. Operational Metrics")
shr = st.sidebar.number_input("Station Heat Rate (kCal/kWh)", min_value=1800.0, max_value=3000.0, value=2375.0, step=5.0)
fuel_price = st.sidebar.number_input("Landed Coal Price (Rs/kg)", min_value=1.0, max_value=10.0, value=3.5, step=0.1)
fuel_gcv = st.sidebar.number_input("Coal GCV (kCal/kg)", min_value=3000.0, max_value=6000.0, value=4000.0, step=50.0)
aux_cons = st.sidebar.slider("Auxiliary Consumption (%)", 2.0, 15.0, 5.25, 0.25)

# --- RUN CALCULATIONS ---
model = ThermalTariffCalculator(
    ic_mw, napaf, capital_cost, actual_equity_pct, pm_cost_pct, initial_spares_claimed,
    roe_base, debt_rate, om_norm, shr, fuel_price, fuel_gcv, aux_cons
)
model.run_calculations()

# --- MAIN DASHBOARD DISPLAY ---
col1, col2 = st.columns([1, 1.2])

# Column 1: Capital Structure & Generation
with col1:
    st.subheader("🏦 Capital Validation & Generation")
    
    st.markdown("#### Capital Structure")
    c1, c2 = st.columns(2)
    c1.metric("Normative Equity (Capped 30%)", f"Rs {model.normative_equity_val:,.0f} Cr")
    c2.metric("Normative Debt", f"Rs {model.normative_debt_val:,.0f} Cr")
    
    if not model.is_spares_valid:
        st.error(f"❌ Claimed Spares exceed the 4% CERC cap by Rs {model.spares_excess:,.2f} Cr.")
    
    st.markdown("#### Annual Energy Output")
    st.info(f"**Ex-Bus Generation:** {model.ex_bus_gen_kwh / 1000000:,.2f} Million Units (MUs) \n\n *(Calculated at {napaf}% availability minus {aux_cons}% auxiliary consumption)*")

# Column 2: Final Tariff Outputs
with col2:
    st.subheader("💰 Tariff Breakdown")
    
    st.markdown("#### 1. Annual Fixed Cost (AFC)")
    f1, f2 = st.columns(2)
    f1.metric("Return on Equity", f"Rs {model.return_on_equity:,.2f} Cr")
    f2.metric("Interest on Debt", f"Rs {model.interest_on_debt:,.2f} Cr")
    
    f3, f4 = st.columns(2)
    f3.metric("Depreciation", f"Rs {model.depreciation:,.2f} Cr")
    f4.metric("O&M Expenses", f"Rs {model.om_expenses_cr:,.2f} Cr")
    
    st.success(f"**Total AFC:** Rs {model.total_afc_cr:,.2f} Cr")
    
    st.divider()
    
    st.markdown("#### 2. Final Per-Unit Tariff (Rs / kWh)")
    t1, t2, t3 = st.columns(3)
    
    t1.metric("Capacity Charge", f"Rs {model.capacity_charge_kwh:.3f}")
    t2.metric("Energy Charge (ECR)", f"Rs {model.ecr_kwh:.3f}")
    t3.metric("Total Tariff", f"Rs {model.total_tariff_kwh:.3f}")

st.divider()
st.caption("Model based on the Central Electricity Regulatory Commission (Terms and Conditions of Tariff) Regulations, 2024. Excludes minor components like Interest on Working Capital for baseline modeling.")
