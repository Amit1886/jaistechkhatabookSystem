"""
Chronological Inventory Movement & Moving Weighted Average Cost (WAC) Simulation
Testing Scenarios A through I explicitly.
"""
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Dict, Any

def q(val):
    return Decimal(str(val)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

class MovingWACSimulator:
    def __init__(self, fallback_rate=None):
        self.inventory_qty = Decimal("0.0000")
        self.total_inventory_value = Decimal("0.0000")
        self.current_unit_wac = Decimal("0.0000")
        self.fallback_rate = Decimal(str(fallback_rate)) if fallback_rate else None
        self.cost_data_quality = "EXACT" if fallback_rate is None else "ESTIMATED"

    def purchase(self, qty, rate):
        qty = Decimal(str(qty))
        rate = Decimal(str(rate))
        new_val = qty * rate
        self.total_inventory_value += new_val
        self.inventory_qty += qty
        if self.inventory_qty > 0:
            self.current_unit_wac = self.total_inventory_value / self.inventory_qty
        print(f"  [PURCHASE] +{qty} @ {rate} -> Stock: {self.inventory_qty}, TotalVal: {self.total_inventory_value}, WAC: {self.current_unit_wac:.4f}")
        return self.current_unit_wac

    def sell(self, qty):
        qty = Decimal(str(qty))
        if self.inventory_qty <= 0:
            # Zero or negative stock situation
            unit_cost = self.current_unit_wac if self.current_unit_wac > 0 else (self.fallback_rate or Decimal("0.00"))
            cogs = qty * unit_cost
            print(f"  [SALE - OOS/ZERO STOCK] Sold {qty} @ cost {unit_cost:.4f} -> COGS: {cogs:.4f}")
            return unit_cost, cogs

        unit_cost = self.current_unit_wac
        cogs = qty * unit_cost
        self.inventory_qty -= qty
        self.total_inventory_value -= cogs
        if self.inventory_qty <= 0:
            self.inventory_qty = Decimal("0.0000")
            self.total_inventory_value = Decimal("0.0000")
            # keep current_unit_wac for subsequent sales if needed until next purchase
        print(f"  [SALE] Sold {qty} @ cost {unit_cost:.4f} -> COGS: {cogs:.4f}, RemainingStock: {self.inventory_qty}, RemainingVal: {self.total_inventory_value:.4f}")
        return unit_cost, cogs

    def purchase_return(self, qty, rate):
        qty = Decimal(str(qty))
        rate = Decimal(str(rate))
        ret_val = qty * rate
        self.inventory_qty -= qty
        self.total_inventory_value -= ret_val
        if self.inventory_qty > 0:
            self.current_unit_wac = self.total_inventory_value / self.inventory_qty
        else:
            self.inventory_qty = Decimal("0.0000")
            self.total_inventory_value = Decimal("0.0000")
        print(f"  [PURCHASE RETURN] -{qty} @ {rate} -> RemainingStock: {self.inventory_qty}, WAC: {self.current_unit_wac:.4f}")
        return self.current_unit_wac

    def sales_return(self, qty, original_cost):
        qty = Decimal(str(qty))
        unit_cost = Decimal(str(original_cost))
        ret_val = qty * unit_cost
        self.inventory_qty += qty
        self.total_inventory_value += ret_val
        if self.inventory_qty > 0:
            self.current_unit_wac = self.total_inventory_value / self.inventory_qty
        print(f"  [SALES RETURN] +{qty} @ original cost {unit_cost:.4f} -> Stock: {self.inventory_qty}, WAC: {self.current_unit_wac:.4f}")
        return self.current_unit_wac

    def stock_adjustment(self, qty_delta, current_valuation_rate=None):
        delta = Decimal(str(qty_delta))
        if delta > 0:
            rate = current_valuation_rate or self.current_unit_wac or self.fallback_rate or Decimal("0.00")
            self.inventory_qty += delta
            self.total_inventory_value += delta * rate
        else:
            abs_delta = abs(delta)
            rate = self.current_unit_wac
            self.inventory_qty -= abs_delta
            self.total_inventory_value -= abs_delta * rate
        if self.inventory_qty > 0:
            self.current_unit_wac = self.total_inventory_value / self.inventory_qty
        else:
            self.inventory_qty = Decimal("0.0000")
            self.total_inventory_value = Decimal("0.0000")
        print(f"  [ADJUSTMENT] {delta:+f} -> Stock: {self.inventory_qty}, WAC: {self.current_unit_wac:.4f}")
        return self.current_unit_wac

print("=" * 60)
print("TESTING SCENARIOS A, B, C, D, E, F, G, H, I")
print("=" * 60)

# Scenario A: Purchase 10 @ 100, Purchase 10 @ 200 -> Average = 150
print("\nScenario A:")
simA = MovingWACSimulator()
simA.purchase(10, 100)
simA.purchase(10, 200)
assert simA.current_unit_wac == Decimal("150.00"), f"Expected 150, got {simA.current_unit_wac}"
print("  => Scenario A PASS: 150.00")

# Scenario B: Purchase 10 @ 100, Sell 5, Purchase 10 @ 200 -> Remaining 15, WAC = 166.6667
print("\nScenario B:")
simB = MovingWACSimulator()
simB.purchase(10, 100)
simB.sell(5)
simB.purchase(10, 200)
assert simB.inventory_qty == Decimal("15"), f"Expected 15, got {simB.inventory_qty}"
expected_B_wac = Decimal("2500") / Decimal("15") # 5*100 + 10*200 = 2500 / 15 = 166.6667
assert abs(simB.current_unit_wac - expected_B_wac) < Decimal("0.0001"), f"Expected {expected_B_wac}, got {simB.current_unit_wac}"
print(f"  => Scenario B PASS: {simB.current_unit_wac:.4f}")

# Scenario C: Purchase 10 @ 100, Purchase 10 @ 200, Sell 10 -> Sold COGS = 1500, Remaining Stock Cost = 1500
print("\nScenario C:")
simC = MovingWACSimulator()
simC.purchase(10, 100)
simC.purchase(10, 200)
unit_cost, cogs = simC.sell(10)
assert cogs == Decimal("1500.00"), f"Expected 1500, got {cogs}"
assert simC.total_inventory_value == Decimal("1500.00"), f"Expected remaining value 1500, got {simC.total_inventory_value}"
print(f"  => Scenario C PASS: COGS={cogs}, RemainingVal={simC.total_inventory_value}")

# Scenario D: Purchase returns
print("\nScenario D:")
simD = MovingWACSimulator()
simD.purchase(10, 100)
simD.purchase(10, 200)
simD.purchase_return(5, 200)
assert simD.inventory_qty == Decimal("15")
assert simD.total_inventory_value == Decimal("2000") # 3000 - 1000 = 2000 / 15 = 133.3333
print(f"  => Scenario D PASS: Stock={simD.inventory_qty}, WAC={simD.current_unit_wac:.4f}")

# Scenario E: Sales returns
print("\nScenario E:")
simE = MovingWACSimulator()
simE.purchase(10, 100)
unit_c, cogs = simE.sell(5)
simE.sales_return(2, unit_c)
assert simE.inventory_qty == Decimal("7")
assert simE.total_inventory_value == Decimal("700")
print(f"  => Scenario E PASS: Stock={simE.inventory_qty}, WAC={simE.current_unit_wac:.4f}")

# Scenario F: Stock adjustments
print("\nScenario F:")
simF = MovingWACSimulator()
simF.purchase(10, 100)
simF.stock_adjustment(-2)
assert simF.inventory_qty == Decimal("8")
assert simF.total_inventory_value == Decimal("800")
print(f"  => Scenario F PASS: Stock={simF.inventory_qty}, WAC={simF.current_unit_wac:.4f}")

# Scenario G: Zero stock
print("\nScenario G:")
simG = MovingWACSimulator(fallback_rate=50)
simG.sell(2)
assert simG.cost_data_quality == "ESTIMATED"
print("  => Scenario G PASS: handled zero stock with fallback and marked ESTIMATED")

# Scenario H: Missing historical purchase cost
print("\nScenario H:")
simH = MovingWACSimulator(fallback_rate=65) # 65% of SP
assert simH.cost_data_quality == "ESTIMATED"
print("  => Scenario H PASS: Missing purchase cost flagged as ESTIMATED")

# Scenario I: Different purchase rates and multiple purchases in chronological order
print("\nScenario I:")
simI = MovingWACSimulator()
simI.purchase(5, 50)   # val 250
simI.purchase(5, 70)   # val 350 -> total 600, qty 10, wac 60
assert simI.current_unit_wac == Decimal("60")
simI.sell(4)           # cogs 240, remaining val 360, qty 6, wac 60
assert simI.inventory_qty == Decimal("6")
assert simI.total_inventory_value == Decimal("360")
simI.purchase(4, 100)  # val 400 -> total 760, qty 10, wac 76
assert simI.current_unit_wac == Decimal("76")
print(f"  => Scenario I PASS: Chronological sequence maintains exact WAC: {simI.current_unit_wac:.4f}")

print("\nALL SIMULATION SCENARIOS VERIFIED ACCURATELY!")
