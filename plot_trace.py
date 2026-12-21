#!/usr/bin/env python3
import csv
import math
import matplotlib.pyplot as plt
INPUT_FILE = "benchmark_samples.csv"
#arrays
time = []
wall_power = []
package_power = []
temperature = []
cpu = []
memory = []
frequency = []
with open(INPUT_FILE, "r") as f:
    reader = csv.DictReader(f)

    for row in reader:

        try:
            timestamp = float(row["timestamp"])
        except (ValueError, TypeError):
            continue

        time.append(timestamp)

        try:
            wall_power.append(
                float(row["tasmota_power_w"])
            )
        except (ValueError, TypeError):
            wall_power.append(math.nan)

        try:
            package_power.append(
                float(row["package_power_w"])
            )
        except (ValueError, TypeError):
            package_power.append(math.nan)
        try:
            temperature.append(
                float(row["temperature_max_c"])
            )
        except (ValueError, TypeError):
            temperature.append(math.nan)

        try:
            cpu.append(
                float(row["cpu_percent"])
            )
        except (ValueError, TypeError):
            cpu.append(math.nan)

        try:
            memory.append(
                float(row["memory_percent"])
            )
        except (ValueError, TypeError):
            memory.append(math.nan)

        try:
            frequency.append(
                float(row["frequency_average_mhz"])
            )
        except (ValueError, TypeError):
            frequency.append(math.nan)
if not time:
    print("ERROR: No benchmark samples found.")

    raise SystemExit(1)


start_time = time[0]

relative_time = [
    t - start_time
    for t in time
]


def make_plot(
    x,
    y,
    xlabel,
    ylabel,
    title,
    filename
):

    plt.figure(figsize=(12, 5))

    plt.plot(
        x,
        y,
        linewidth=1.5
    )

    plt.xlabel(xlabel)

    plt.ylabel(ylabel)

    plt.title(title)

    plt.grid(True)

    plt.tight_layout()

    plt.savefig(
        filename,
        dpi=200
    )

    plt.close()

make_plot(
    relative_time,
    wall_power,
    "Benchmark Time (s)",
    "Wall Power (W)",
    "P11 Wall Power",
    "P11_wall_power.png"
)


make_plot(
    relative_time,
    package_power,
    "Benchmark Time (s)",
    "Package Power (W)",
    "Intel RAPL Package Power",
    "rapl_package_power_intel.png"
)


make_plot(
    relative_time,
    temperature,
    "Benchmark Time (s)",
    "Temperature (°C)",
    "CPU Temperature",
    "cpu_temperature.png"
)


make_plot(
    relative_time,
    cpu,
    "Benchmark Time (s)",
    "CPU Utilization (%)",
    "CPU Utilization",
    "cpu_utilization.png"
)


make_plot(
    relative_time,
    memory,
    "Benchmark Time (s)",
    "Memory Utilization (%)",
    "Memory Utilization",
    "memory_utilization.png"
)


make_plot(
    relative_time,
    frequency,
    "Benchmark Time (s)",
    "CPU Frequency (MHz)",
    "CPU Frequency",
    "cpu_frequency.png"
)

print()

print("." * 45)

print("EdgeAI-Monitor plots created")

print("." * 45)

print()

print("Input:")

print(f"  {INPUT_FILE}")

print()

print("Output:")

print("  P11_wall_power.png")

print("  intel_rapl_package_power.png")
print("  cpu_temperature.png")
print("  cpu_utilization.png")
print("  memory_utilization.png")
print("  cpu_frequency.png")
print()
print(
    f"Benchmark samples plotted: "
    f"{len(relative_time)}"
)
print(
    f"Benchmark plotting duration: "
    f"{relative_time[-1]:.3f} s"
)
print()
