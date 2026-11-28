
import pandas as pd


def analyze_peak_times(
    csv_path="intelligence/resource_history.csv",
    cpu_threshold=80,
    memory_threshold=80
):
    try:
        # Load historical monitoring data
        data = pd.read_csv(csv_path)

        required_columns = [
            "timestamp",
            "resource_id",
            "cpu_usage",
            "memory_usage",
            "monthly_cost"
        ]

        for column in required_columns:
            if column not in data.columns:
                raise ValueError(
                    f"Missing column: {column}"
                )

        # Validate timestamps and numeric values
        data["timestamp"] = pd.to_datetime(
            data["timestamp"], errors="coerce"
        )

        for column in [
            "cpu_usage",
            "memory_usage",
            "monthly_cost"
        ]:
            data[column] = pd.to_numeric(
                data[column], errors="coerce"
            )

        data = data.dropna(
            subset=required_columns
        )

        if data.empty:
            raise ValueError("No valid historical records.")

        if (
            (data["cpu_usage"] < 0).any()
            or (data["cpu_usage"] > 100).any()
            or (data["memory_usage"] < 0).any()
            or (data["memory_usage"] > 100).any()
            or (data["monthly_cost"] < 0).any()
        ):
            raise ValueError("Invalid usage or cost values.")

        # Extract hour and date
        data["hour"] = data["timestamp"].dt.hour
        data["date"] = data["timestamp"].dt.date

        results = []

        # Analyze each cloud resource separately
        for resource_id, group in data.groupby("resource_id"):

            cpu_peak_index = group["cpu_usage"].idxmax()
            memory_peak_index = group["memory_usage"].idxmax()

            # Find hours with repeated high CPU usage
            high_cpu = group[
                group["cpu_usage"] >= cpu_threshold
            ]

            cpu_peak_days = (
                high_cpu.groupby("hour")["date"]
                .nunique()
            )

            recurring_cpu_hours = cpu_peak_days[
                cpu_peak_days >= 2
            ].index.tolist()

            # Find hours with repeated high memory usage
            high_memory = group[
                group["memory_usage"] >= memory_threshold
            ]

            memory_peak_days = (
                high_memory.groupby("hour")["date"]
                .nunique()
            )

            recurring_memory_hours = memory_peak_days[
                memory_peak_days >= 2
            ].index.tolist()

            results.append({
                "resource_id": resource_id,

                "average_cpu": round(
                    group["cpu_usage"].mean(), 2
                ),

                "peak_cpu": round(
                    group["cpu_usage"].max(), 2
                ),

                "p95_cpu": round(
                    group["cpu_usage"].quantile(0.95), 2
                ),

                "cpu_peak_timestamp": str(
                    group.loc[cpu_peak_index, "timestamp"]
                ),

                "average_memory": round(
                    group["memory_usage"].mean(), 2
                ),

                "peak_memory": round(
                    group["memory_usage"].max(), 2
                ),

                "p95_memory": round(
                    group["memory_usage"].quantile(0.95), 2
                ),

                "memory_peak_timestamp": str(
                    group.loc[memory_peak_index, "timestamp"]
                ),

                "recurring_cpu_peak_hours": [
                    f"{hour:02d}:00"
                    for hour in recurring_cpu_hours
                ],

                "recurring_memory_peak_hours": [
                    f"{hour:02d}:00"
                    for hour in recurring_memory_hours
                ],

                "high_cpu_readings": len(high_cpu),
                "high_memory_readings": len(high_memory)
            })

        return pd.DataFrame(results), None

    except FileNotFoundError:
        return None, "Peak-time history file not found."

    except Exception as error:
        return None, str(error)
