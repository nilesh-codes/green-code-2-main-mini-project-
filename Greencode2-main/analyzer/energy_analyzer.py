import ast

# ---------------------------------------------------------------------------
# GSF Carbon Emission Calculation
# Formula: C = E × I
#   E = energy consumption in kWh
#   I = carbon intensity (gCO2e per kWh)
# Conversion: 1 Joule = 2.77778 × 10⁻⁷ kWh
# ---------------------------------------------------------------------------

JOULES_TO_KWH = 2.77778e-7          # 1 J in kWh
CARBON_INTENSITY = 400               # gCO2e per kWh (GSF global average)


def calculate_carbon_emission(energy_joules):
    """Reusable GSF-based carbon emission calculator.

    Args:
        energy_joules (float): Energy consumption in Joules.

    Returns:
        dict with:
            energy_joules   – input energy (J)
            energy_kwh      – converted energy (kWh)
            co2_grams       – CO₂ emissions (gCO2e)
            energy_kwh_sci  – kWh in scientific notation string
            co2_grams_sci   – gCO2e in scientific notation string
    """
    energy_kwh = energy_joules * JOULES_TO_KWH
    co2_grams = energy_kwh * CARBON_INTENSITY  # C = E × I

    return {
        "energy_joules": energy_joules,
        "energy_kwh": energy_kwh,
        "co2_grams": co2_grams,
        "energy_kwh_sci": f"{energy_kwh:.4e}",
        "co2_grams_sci": f"{co2_grams:.4e}",
    }


def analyze_energy(python_code, c_code):
    try:
        tree = ast.parse(python_code)

        arithmetic_ops = 0
        loop_count = 0
        avg_iterations = 0
        function_calls = 0
        string_ops = 0
        total_nodes = 0

        for node in ast.walk(tree):
            total_nodes += 1
            if isinstance(node, ast.BinOp):
                arithmetic_ops += 1
            elif isinstance(node, ast.For):
                loop_count += 1
                iters = 100
                if isinstance(node.iter, ast.Call) and getattr(node.iter.func, 'id', '') == 'range':
                    try:
                        args = node.iter.args
                        if len(args) == 1 and isinstance(args[0], ast.Constant):
                            iters = int(args[0].value)
                        elif len(args) == 2 and isinstance(args[0], ast.Constant) and isinstance(args[1], ast.Constant):
                            iters = int(args[1].value) - int(args[0].value)
                    except:
                        pass
                avg_iterations += iters
            elif isinstance(node, ast.While):
                loop_count += 1
                avg_iterations += 100
            elif isinstance(node, ast.Call):
                function_calls += 1
                if getattr(node.func, 'id', '') in ['len', 'print']:
                    string_ops += 1
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                string_ops += 1
            elif isinstance(node, ast.JoinedStr):
                string_ops += 1

        if loop_count > 0:
            avg_iters = avg_iterations / loop_count
        else:
            avg_iters = 0

        # Dynamic Operation Weights (Anchored around Pereira et al. 2017 averages)
        python_energy = (
            (arithmetic_ops * 35.5) +
            (loop_count * avg_iters * 130.2) +
            (function_calls * 95.8) +
            (string_ops * 65.4) +
            (total_nodes * 25.0)
        )

        c_energy = (
            (arithmetic_ops * 1.0) +
            (loop_count * avg_iters * 0.5) +
            (function_calls * 1.5) +
            (string_ops * 2.5) +
            (total_nodes * 0.8)
        )

        if python_energy == 0:
            python_energy = 75.88
            c_energy = 1.00

    except:
        python_energy = len(python_code.split('\n')) * 75.88
        c_energy = len(python_code.split('\n')) * 1.00
        estimated_ops = len(python_code.split('\n')) * 10

    energy_saved_percent = ((python_energy - c_energy) / python_energy) * 100

    # CO2 Real Context (65W CPU execution time estimate)
    scale_factor = 1_000_000
    if 'estimated_ops' not in locals():
        estimated_ops = python_energy / 25.0

    time_seconds = (estimated_ops / 1e9) * scale_factor

    # Total actual scaled Joules (Watt-seconds)
    python_joules = 65 * time_seconds * python_energy / 100
    c_joules = 65 * time_seconds * c_energy / 100
    joules_saved = python_joules - c_joules

    kwh_saved = joules_saved / 3600000
    co2_reduced_grams = kwh_saved * 233 * 1000

    # ── GSF Carbon Emission Breakdown ──────────────────────────────────
    original_emission = calculate_carbon_emission(python_joules)
    optimized_emission = calculate_carbon_emission(c_joules)

    if original_emission["co2_grams"] > 0:
        emission_reduction_percent = round(
            ((original_emission["co2_grams"] - optimized_emission["co2_grams"])
             / original_emission["co2_grams"]) * 100, 2
        )
    else:
        emission_reduction_percent = 0.0

    return {
        "energy_saved_percent": round(energy_saved_percent, 2),
        "co2_reduced_grams": round(co2_reduced_grams, 6),
        # New: GSF carbon emission data
        "carbon_emission": {
            "original": original_emission,
            "optimized": optimized_emission,
            "reduction_percent": emission_reduction_percent,
            "carbon_intensity": CARBON_INTENSITY,
        }
    }
