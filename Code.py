class ThermalTariffCalculator:
    def __init__(self, capital_cost, actual_equity_pct, pm_cost_pct, initial_spares_claimed,
                 roe_base, debt_rate, shr, fuel_price, fuel_gcv, aux_cons):
        # 1. Capital Parameters
        self.capital_cost = capital_cost
        self.actual_equity_pct = actual_equity_pct
        self.pm_cost_pct = pm_cost_pct
        self.initial_spares_claimed = initial_spares_claimed
        
        # 2. Financial Rates
        self.roe_base = roe_base
        self.debt_rate = debt_rate
        
        # 3. Operational Parameters
        self.shr = shr
        self.fuel_price = fuel_price
        self.fuel_gcv = fuel_gcv
        self.aux_cons = aux_cons

    def validate_capital_structure(self):
        """
        Enforces CERC regulations on Debt-Equity Ratio and Initial Spares.
        """
        # CERC restricts equity to 30% for tariff purposes; excess is treated as debt
        self.normative_equity_pct = min(self.actual_equity_pct, 30)
        self.normative_debt_pct = 100 - self.normative_equity_pct
        
        self.normative_equity_val = (self.normative_equity_pct / 100) * self.capital_cost
        self.normative_debt_val = (self.normative_debt_pct / 100) * self.capital_cost
        
        # Initial Spares Capped at 4% of Plant & Machinery (P&M) Cost
        self.pm_cost = (self.pm_cost_pct / 100) * self.capital_cost
        self.max_allowed_spares = 0.04 * self.pm_cost
        
        if self.initial_spares_claimed <= self.max_allowed_spares:
            self.spares_status = "Within Limits (Valid)"
        else:
            self.spares_status = f"Exceeds Cap by Rs {self.initial_spares_claimed - self.max_allowed_spares:.2f} Cr"

    def calculate_fixed_costs(self):
        """
        Calculates the primary components of the Annual Fixed Cost (Capacity Charge).
        """
        self.return_on_equity = self.normative_equity_val * (self.roe_base / 100)
        self.interest_on_debt = self.normative_debt_val * (self.debt_rate / 100)
        
        # Assuming standard straight-line depreciation rate at ~5.28% for base calculation
        self.depreciation = self.capital_cost * 0.0528
        
        self.total_afc_base = self.return_on_equity + self.interest_on_debt + self.depreciation

    def calculate_energy_charge_rate(self):
        """
        Calculates the variable Energy Charge Rate (ECR) per kWh.
        """
        # ECR Formula: ((SHR * FuelPrice) / FuelGCV) / (1 - (AuxCons/100))
        gross_energy_cost = (self.shr * self.fuel_price) / self.fuel_gcv
        self.ecr = gross_energy_cost / (1 - (self.aux_cons / 100))

    def generate_report(self):
        """
        Compiles the calculations into a readable terminal report.
        """
        self.validate_capital_structure()
        self.calculate_fixed_costs()
        self.calculate_energy_charge_rate()
        
        report = f"""
        =========================================
        CERC 2024 TARIFF DETERMINATION REPORT
        =========================================
        1. REGULATORY CAPITAL VALIDATION
        - Total Capital Cost: Rs {self.capital_cost} Cr
        - Actual Equity: {self.actual_equity_pct}%
        - Normative Equity (Capped at 30%): {self.normative_equity_pct}% (Rs {self.normative_equity_val:.2f} Cr)
        - Normative Debt: {self.normative_debt_pct}% (Rs {self.normative_debt_val:.2f} Cr)
        
        - Plant & Machinery Cost: Rs {self.pm_cost:.2f} Cr
        - Max Allowed Spares (4% of P&M): Rs {self.max_allowed_spares:.2f} Cr
        - Spares Claimed: Rs {self.initial_spares_claimed} Cr
        - Spares Check: {self.spares_status}

        2. ANNUAL FIXED COST (AFC) - CORE COMPONENTS
        - Return on Equity (RoE): Rs {self.return_on_equity:.2f} Cr
        - Interest on Debt: Rs {self.interest_on_debt:.2f} Cr
        - Depreciation: Rs {self.depreciation:.2f} Cr
        -----------------------------------------
        TOTAL CORE AFC: Rs {self.total_afc_base:.2f} Cr
        (Note: Excludes normative O&M and Interest on Working Capital)

        3. ENERGY CHARGE RATE (ECR)
        - Gross Station Heat Rate: {self.shr} kCal/kWh
        - Landed Fuel Cost: Rs {self.fuel_price} / kg
        - Fuel GCV: {self.fuel_gcv} kCal/kg
        - Aux Consumption: {self.aux_cons}%
        -----------------------------------------
        FINAL ECR: Rs {self.ecr:.3f} per kWh
        =========================================
        """
        return report

# =====================================================================
# MODEL EXECUTION: Adjust the variables below to test different scenarios
# =====================================================================
plant = ThermalTariffCalculator(
    capital_cost=5000,            # Total Capital Cost in Rs Crores
    actual_equity_pct=35,         # Actual Equity Deployed in % (Will be capped at 30%)
    pm_cost_pct=80,               # Plant & Machinery Cost as a % of Capital Cost
    initial_spares_claimed=170,   # Claimed Initial Spares in Rs Crores
    
    roe_base=15.5,                # Base Return on Equity Rate in %
    debt_rate=8.0,                # Interest Rate on Debt in %
    
    shr=2375,                     # Station Heat Rate in kCal/kWh
    fuel_price=3.5,               # Landed Coal Price in Rs/kg
    fuel_gcv=4000,                # Gross Calorific Value of Coal in kCal/kg
    aux_cons=5.25                 # Auxiliary Energy Consumption in %
)

print(plant.generate_report())
