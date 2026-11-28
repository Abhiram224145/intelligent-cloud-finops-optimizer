
import pandas as pd
from sklearn.ensemble import IsolationForest

from intelligence.peak_time_analysis import analyze_peak_times


def analyze_resources(data):

    data = data.copy()

    # ---------------------------------
    # 1. Validate required columns
    # ---------------------------------

    required_columns = [
        "resource_id",
        "resource_type",
        "cpu_usage",
        "memory_usage",
        "monthly_cost",
    ]

    for column in required_columns:
        if column not in data.columns:
            raise ValueError(f"Missing column: {column}")

    numeric_columns = [
        "cpu_usage",
        "memory_usage",
        "monthly_cost",
    ]

    for column in numeric_columns:
        data[column] = pd.to_numeric(
            data[column], errors="raise"
        )

    if data[numeric_columns].isna().any().any():
        raise ValueError("Numeric values cannot be empty.")

    if (
        (data["cpu_usage"] < 0).any()
        or (data["cpu_usage"] > 100).any()
        or (data["memory_usage"] < 0).any()
        or (data["memory_usage"] > 100).any()
        or (data["monthly_cost"] < 0).any()
    ):
        raise ValueError("Invalid resource usage or cost.")

    # ---------------------------------
    # 2. Existing resource analysis
    # ---------------------------------

    data["recommendation"] = "Normal usage"

    idle = (
        (data["cpu_usage"] < 10)
        & (data["memory_usage"] < 20)
    )

    oversized = (
        (data["cpu_usage"] < 30)
        & (data["memory_usage"] < 30)
        & ~idle
    )

    data.loc[idle, "recommendation"] = (
        "Review idle resource"
    )

    data.loc[oversized, "recommendation"] = (
        "Consider downsizing"
    )

    # ---------------------------------
    # 3. Isolation Forest anomaly detection
    # ---------------------------------

    if len(data) >= 5:

        model = IsolationForest(
            contamination=0.15,
            random_state=42
        )

        features = data[numeric_columns]

        data["anomaly"] = (
            model.fit_predict(features) == -1
        )

    else:
        data["anomaly"] = False

    # ---------------------------------
    # 4. Initialize peak-time columns
    # ---------------------------------

    data["peak_cpu"] = float("nan")
    data["peak_memory"] = float("nan")
    data["p95_cpu"] = float("nan")
    data["p95_memory"] = float("nan")

    data["recurring_cpu_peak_hours"] = None
    data["recurring_memory_peak_hours"] = None

    data["peak_history_status"] = "Unavailable"
    data["peak_risk"] = False

    # ---------------------------------
    # 5. Integrate historical peak analysis
    # ---------------------------------

    try:

        peak_results, peak_error = analyze_peak_times()

        if (
            peak_error is None
            and peak_results is not None
            and not peak_results.empty
        ):

            peak_columns = [
                "resource_id",
                "peak_cpu",
                "peak_memory",
                "p95_cpu",
                "p95_memory",
                "recurring_cpu_peak_hours",
                "recurring_memory_peak_hours",
            ]

            peak_data = peak_results[peak_columns].copy()

            # Merge historical results with current resources
            data = data.drop(
                columns=[
                    "peak_cpu",
                    "peak_memory",
                    "p95_cpu",
                    "p95_memory",
                    "recurring_cpu_peak_hours",
                    "recurring_memory_peak_hours",
                ]
            ).merge(
                peak_data,
                on="resource_id",
                how="left"
            )

            # Mark resources with historical measurements
            data["peak_history_status"] = data["peak_cpu"].notna().map(
                {
                    True: "Available",
                    False: "Unavailable"
                }
            )

            # ---------------------------------
            # 6. Detect peak workload risk
            # ---------------------------------

            high_cpu_peak = data["peak_cpu"] >= 80
            high_memory_peak = data["peak_memory"] >= 80

            recurring_cpu = (
                data["recurring_cpu_peak_hours"].apply(
                    lambda value: (
                        isinstance(value, list)
                        and len(value) > 0
                    )
                )
            )

            recurring_memory = (
                data["recurring_memory_peak_hours"].apply(
                    lambda value: (
                        isinstance(value, list)
                        and len(value) > 0
                    )
                )
            )

            data["peak_risk"] = (
                high_cpu_peak
                | high_memory_peak
                | recurring_cpu
                | recurring_memory
            ).fillna(False)

    except Exception as error:

        # Keep the original resource analysis available
        data["peak_history_status"] = "Unavailable"
        data["peak_risk"] = False

        print(
            f"Peak-time analysis unavailable: {error}"
        )

    # ---------------------------------
    # 7. Peak-aware recommendation safety
    # ---------------------------------

    candidate = idle | oversized

    peak_risk = data["peak_risk"].fillna(False)

    unavailable_history = (
        data["peak_history_status"] == "Unavailable"
    )

    unsafe_to_downsize = candidate & (
        peak_risk | unavailable_history
    )

    data.loc[
        unsafe_to_downsize,
        "recommendation"
    ] = "Peak-time review required before downsizing"

    data.loc[
        candidate & ~peak_risk & ~unavailable_history,
        "recommendation"
    ] = "Peak history reviewed - optimization candidate"

    # Final override for resources with historical peak risk
    data.loc[
        peak_risk,
        "recommendation"
    ] = "High peak workload detected - avoid downsizing"

    # ---------------------------------
    # 8. Calculate estimated savings
    # ---------------------------------

    data["estimated_savings"] = 0.0

    safe_idle = (
        idle
        & ~peak_risk
        & ~unavailable_history
    )

    safe_oversized = (
        oversized
        & ~peak_risk
        & ~unavailable_history
    )

    data.loc[
        safe_idle,
        "estimated_savings"
    ] = (
        data.loc[safe_idle, "monthly_cost"] * 0.50
    )

    data.loc[
        safe_oversized,
        "estimated_savings"
    ] = (
        data.loc[safe_oversized, "monthly_cost"] * 0.20
    )

    data["estimated_savings"] = (
        data["estimated_savings"].round(2)
    )

    # ---------------------------------
    # 9. Return final analysis
    # ---------------------------------

    return data
