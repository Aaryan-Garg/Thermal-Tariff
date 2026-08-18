import streamlit as st

# ==========================================
# 1. TARIFF CALCULATION ENGINE
# ==========================================
class ThermalTariffCalculator:
    def __init__(self, ic_mw, napaf, is_pit_head, capital_cost, actual_equity_pct, pm_cost_pct, initial_spares_claimed,
                 roe_base, debt_rate, wc_interest_rate, om_norm, shr, 
                 primary_fuel_price, primary_fuel_gcv, sec_fuel_price_kl, aux_cons):
        # 1. Plant Specifications
        self.ic_mw = ic_mw
        self.napaf = napaf
        self.is_pit_head = is_pit_head 
        
        # 2. Capital & Spares
        self.capital_cost = capital_cost
        self.actual_equity_pct = actual_equity_pct
        self.pm_cost_pct = pm_cost_pct
        self.initial_spares_claimed = initial_spares_claimed
        
        # 3. Financial Rates
        self.roe_base = roe_base
        self.debt_rate = debt_rate
        self.wc_interest_rate = wc_interest_rate / 100.0
        self.om_norm = om_norm 
        
        # 4. Operational Metrics (Primary & Secondary Fuel)
        self.shr = shr
        self.primary_fuel_price = primary_fuel_price  # Rs/kg (LPPF)
        self.primary_fuel_gcv = primary_fuel_gcv      # kCal/kg (CVPF)
        
        self.sfc = 0.50                               # Normative SFC: 0.50 ml/kWh for coal
        self.sec_fuel_gcv = 10.0                      # Approx 10 kCal/ml for secondary fuel (CVSF)
        
        # FIXED UNIT CONVERSION: Rs/kL to Rs/ml (1 kL = 1,000,000 ml)
        self.sec_fuel_price = sec_fuel_price_kl / 1000000.0 
        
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

        # --- Base Fixed Costs ---
        self.return_on_equity = self.normative_equity_val * (self.roe_base / 100.0)
        self.interest_on_debt = self.normative_debt_val * (self.debt_rate / 100.0)
        self.depreciation = self.capital_cost * 0.0528
        self.om_expenses_cr = (self.ic_mw * self.om_norm) / 100.0
        
        self.base_afc_cr = self.return_on_equity + self.interest_on_debt + self.depreciation + self.om_expenses_cr

        # --- Energy Generation & Charge Rate (ECR) ---
        self.gross_gen_kwh = self.ic_mw * 1000 * 8760 * (self.napaf / 100.0)
        self.ex_bus_gen_kwh = self.gross_gen_kwh * (1.0 - (self.aux_cons / 100.0))

        # ECR Formula per CERC Reg 64(3)(a)
        # ECR = {[(SHR - SFC x CVSF) x LPPF / CVPF] + (SFC x LPSFi)} / (1 - AUX/100)
        self.heat_from_coal = self.shr - (self.sfc * self.sec_fuel_gcv)
        self.cost_of_coal_per_unit = self.heat_from_coal * (self.primary_fuel_price / self.primary_fuel_gcv)
        self.cost_of_sec_fuel_per_unit = self.sfc * self.sec_fuel_price
        
        self.gross_energy_cost_kwh = self.cost_of_coal_per_unit + self.cost_of_sec_fuel_per_unit
        self.ecr_kwh = self.gross_energy_cost_kwh / (1 - (self.aux_cons / 100.0))
        
        self.annual_energy_charges_cr = (self.ecr_kwh * self.ex_bus_gen_kwh) / 10000000.0

        # --- Interest on Working Capital (IoWC) per CERC Reg 34(1)(a) ---
        # 1. Primary Fuel (Coal) Working Capital
        coal_days = 10 if self.is_pit_head else 20
        annual_coal_req_kg = (self.gross_gen_kwh * self.heat_from_coal) / self.primary_fuel_gcv
        daily_coal_cost_cr = ((annual_coal_req_kg / 365.0) * self.primary_fuel_price) / 10000000.0
        
        self.wc_coal_stock = daily_coal_cost_cr * coal_days          # 10 or 20 days stock
        self.wc_coal_advance = daily_coal_cost_cr * 30.0             # 30 days advance
        
        # 2. Secondary Fuel Oil (SFO) Working Capital
        daily_sec_fuel_cost_cr = ((self.gross_gen_kwh * self.sfc / 365.0) * self.sec_fuel_price) / 10000000.0
        self.wc_sec_fuel = daily_sec_fuel_cost_cr * 60.0             # 2 months (60 days)
        
        # 3. O&M & Spares
        self.wc_om_1_month = self.om_expenses_cr / 12.0              # 1 month O&M
        self.wc_maintenance_spares = 0.20 * self.om_expenses_cr      # 20% of O&M
        
        # 4. Iterative Solver for Receivables (Circular Reference Resolution)
        self.interest_on_wc = 0.0
        for _ in range(5):
            self.total_afc_cr = self.base_afc_cr + self.interest_on_wc
            annual_billing = self.total_afc_cr + self.annual_energy_charges_cr
            self.wc_receivables = (45.0 / 365.0) * annual_billing    # 45 days receivables
            
            self.total_working_capital = (self.wc_coal_stock + self.wc_coal_advance + 
                                          self.wc_sec_fuel + self.wc_om_1_month + 
                                          self.wc_maintenance_spares + self.wc_receivables)
            
            self.interest_on_wc = self.total_working_capital * self.wc_interest_rate

        self.total_afc_cr = self.base_afc_cr + self.interest_on_wc
        
        # --- Final Per Unit Tariff ---
        self.capacity_charge_kwh = (self.total_afc_cr * 10000000.0) / self.ex_bus_gen_kwh
        self.total_tariff_kwh = self.capacity_charge_kwh + self.ecr_kwh

# ==========================================
# 2. STREAMLIT USER INTERFACE
# ==========================================
st.set_page_config(page_title="CERC 2024 Tariff Engine", page_icon="⚡", layout="wide")

st.title("⚡ CERC 2024 Thermal Power Plant Tariff Calculator")
st.markdown("Determine Annual Fixed Cost, ECR Breakup, and Total Tariff including detailed Working Capital norms.")
st.divider()

# --- SIDEBAR INPUTS ---
st.sidebar.header("⚙️ Model Parameters")

st.sidebar.subheader("1. Plant Specifications")
ic_mw = st.sidebar.number_input("Installed Capacity (MW)", min_value=100.0, max_value=5000.0, value=500.0, step=50.0)
napaf = st.sidebar.slider("Target Availability (NAPAF %)", 50.0, 100.0, 85.0, 1.0)
is_pit_head = st.sidebar.radio("Plant Location Type", options=["Pit-head (10 Days Coal)", "Non-pit-head (20 Days Coal)"]) == "Pit-head (10 Days Coal)"

st.sidebar.subheader("2. Capital & Spares")
capital_cost = st.sidebar.number_input("Capital Cost (Rs Crores)", min_value=500.0, max_value=20000.0, value=3500.0, step=100.0)
actual_equity_pct = st.sidebar.slider("Actual Equity Deployed (%)", 10.0, 50.0, 30.0, 0.5)
pm_cost_pct = st.sidebar.slider("Plant & Machinery (% of Capital Cost)", 50.0, 95.0, 80.0, 1.0)
initial_spares_claimed = st.sidebar.number_input("Initial Spares Claimed (Rs Cr)", min_value=0.0, max_value=1000.0, value=100.0, step=10.0)

st.sidebar.subheader("3. Financial Rates")
roe_base = st.sidebar.slider("Return on Equity Base Rate (%)", 10.0, 20.0, 15.5, 0.1)
debt_rate = st.sidebar.slider("Debt Interest Rate (%)", 5.0, 15.0, 8.0, 0.1)
wc_interest_rate = st.sidebar.number_input("Working Capital Interest Rate (%)", min_value=5.0, max_value=15.0, value=11.5, step=0.1)
om_norm = st.sidebar.number_input("O&M Norm (Rs Lakh/MW)", min_value=10.0, max_value=60.0, value=27.17, step=1.0)

st.sidebar.subheader("4. Fuel & Operational Metrics")
shr = st.sidebar.number_input("Station Heat Rate (kCal/kWh)", min_value=1800.0, max_value=3000.0, value=2375.0, step=5.0)
primary_fuel_price = st.sidebar.number_input("Landed Primary Coal Price (Rs/kg)", min_value=1.0, max_value=10.0, value=3.5, step=0.1)
primary_fuel_gcv = st.sidebar.number_input("Primary Coal GCV (kCal/kg)", min_value=3000.0, max_value=6000.0, value=4000.0, step=50.0)
sec_fuel_price_kl = st.sidebar.number_input("Secondary Fuel Oil Price (Rs/kL)", min_value=10000.0, max_value=150000.0, value=50000.0, step=1000.0)
aux_cons = st.sidebar.slider("Auxiliary Consumption (%)", 2.0, 15.0, 5.25, 0.25)

# --- RUN CALCULATIONS ---
model = ThermalTariffCalculator(
    ic_mw, napaf, is_pit_head, capital_cost, actual_equity_pct, pm_cost_pct, initial_spares_claimed,
    roe_base, debt_rate, wc_interest_rate, om_norm, shr, 
    primary_fuel_price, primary_fuel_gcv, sec_fuel_price_kl, aux_cons
)
model.run_calculations()

# --- MAIN DASHBOARD DISPLAY ---
st.markdown("### 1. Final Tariff Summary (Rs / kWh)")
t1, t2, t3 = st.columns(3)
t1.metric("Capacity Charge (Fixed)", f"Rs {model.capacity_charge_kwh:.3f}")
t2.metric("Energy Charge Rate (Variable)", f"Rs {model.ecr_kwh:.3f}")
t3.metric("Total Tariff", f"Rs {model.total_tariff_kwh:.3f}")

st.divider()

col1, col2 = st.columns([1, 1])

# Column 1: Fixed Costs & Working Capital
with col1:
    st.subheader("🏦 Annual Fixed Cost (AFC) Breakdown")
    f1, f2 = st.columns(2)
    f1.metric("Return on Equity", f"Rs {model.return_on_equity:,.2f} Cr")
    f2.metric("Interest on Debt", f"Rs {model.interest_on_debt:,.2f} Cr")
    f3, f4 = st.columns(2)
    f3.metric("Depreciation", f"Rs {model.depreciation:,.2f} Cr")
    f4.metric("O&M Expenses", f"Rs {model.om_expenses_cr:,.2f} Cr")
    
    with st.expander("Show Interest on Working Capital (IoWC) Breakdown", expanded=True):
        st.markdown("**1. Primary Fuel (Coal) at NAPAF**")
        st.write(f"- Cost of Coal Stock ({10 if model.is_pit_head else 20} days): Rs {model.wc_coal_stock:,.2f} Cr")
        st.write(f"- Coal Advance Payment (30 days): Rs {model.wc_coal_advance:,.2f} Cr")
        
        st.markdown("**2. Secondary Fuel Oil at NAPAF**")
        st.write(f"- Cost of SFO (2 months): Rs {model.wc_sec_fuel:,.2f} Cr")
        
        st.markdown("**3. O&M and Receivables**")
        st.write(f"- O&M Expenses (1 Month): Rs {model.wc_om_1_month:,.2f} Cr")
        st.write(f"- Maintenance Spares (20% of O&M): Rs {model.wc_maintenance_spares:,.2f} Cr")
        st.write(f"- Receivables (45 days capacity + energy): Rs {model.wc_receivables:,.2f} Cr")
        
        st.divider()
        st.write(f"**Total Working Capital Base:** Rs {model.total_working_capital:,.2f} Cr")
        st.write(f"**Working Capital Interest Rate:** {model.wc_interest_rate*100:.2f}%")
        st.metric("Total Interest on Working Capital", f"Rs {model.interest_on_wc:,.2f} Cr")

    st.success(f"**Total AFC:** Rs {model.total_afc_cr:,.2f} Cr")

# Column 2: Energy Charge Breakdown & Capital limits
with col2:
    st.subheader("🔥 Energy Charge Rate (ECR) Breakdown")
    st.write(f"**1. Coal Cost per Unit:** Rs {model.cost_of_coal_per_unit:.3f} / kWh")
    st.caption(f"Calculated using Net SHR of {model.heat_from_coal:.1f} kCal/kWh and Fuel Cost of Rs {(model.primary_fuel_price/model.primary_fuel_gcv):.4f}/kCal")
    
    st.write(f"**2. Secondary Fuel Oil Cost per Unit:** Rs {model.cost_of_sec_fuel_per_unit:.3f} / kWh")
    st.caption(f"Calculated using SFC of {model.sfc} ml/kWh and SFO Price of Rs {model.sec_fuel_price:.4f}/ml")
    
    st.write(f"**3. Gross Energy Cost:** Rs {model.gross_energy_cost_kwh:.3f} / kWh")
    st.info(f"**Final ECR (Adjusted for {model.aux_cons}% Aux Consumption):** Rs {model.ecr_kwh:.3f} / kWh")
    
    st.divider()
    
    st.subheader("🏗️ Regulatory Capital Validation")
    c1, c2 = st.columns(2)
    c1.metric("Normative Equity", f"Rs {model.normative_equity_val:,.0f} Cr", f"Capped at {model.normative_equity_pct}%")
    c2.metric("Normative Debt", f"Rs {model.normative_debt_val:,.0f} Cr", f"{model.normative_debt_pct}%")
    
    if not model.is_spares_valid:
        st.error(f"❌ Claimed Spares exceed the 4% CERC cap by Rs {model.spares_excess:,.2f} Cr.")
    else:
        st.success("✅ Initial Spares claim is within the 4% regulatory cap.")
