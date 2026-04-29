# VANET Routing Protocol Comparison — OMNeT++ / INET 4.4

A simulation project that compares the performance of **three routing protocols** under high-mobility vehicular conditions (VANET), using **OMNeT++ 6.1** and **INET 4.4**.

| Protocol | Type | Node Module | Source |
|----------|------|-------------|--------|
| **AODV** | Reactive (on-demand) | `AodvRouter` | Built-in INET 4.4 |
| **DSDV** | Proactive (table-driven) | `DsdvRouter` | Built-in INET 4.4 |
| **GPSR** | Geographic (position-based) | `GpsrRouter` | Built-in INET 4.4 |

> **No SUMO required.** Vehicular movement is modeled using INET's `RandomWaypointMobility` with speeds of 10–25 m/s (36–90 km/h).

---

## Table of Contents

- [Prerequisites](#prerequisites)
- [Step-by-Step Installation Guide (Windows)](#step-by-step-installation-guide-windows)
- [Project Structure](#project-structure)
- [Running the Simulation](#running-the-simulation)
- [Simulation Parameters](#simulation-parameters)
- [Extracting Results & Generating Graphs](#extracting-results--generating-graphs)
- [Results](#results)
- [Troubleshooting](#troubleshooting)
- [References](#references)

---

## Prerequisites

| Software       | Version  | Notes                                       |
|----------------|----------|---------------------------------------------|
| OMNeT++        | 6.1      | Tested on this version                      |
| INET Framework | 4.4      | Must be built alongside OMNeT++             |
| Python         | 3.8+     | For result analysis and graph generation    |
| pip packages   | —        | `pandas`, `matplotlib`, `numpy`             |

---

## Step-by-Step Installation Guide (Windows)

Follow these steps to set up the complete environment from scratch.

### Step 1: Download OMNeT++ 6.1

1. Go to [https://omnetpp.org/download/](https://omnetpp.org/download/)
2. Download **OMNeT++ 6.1** for Windows (the `.zip` file)
3. Extract to a short path like `D:\omnetpp-6.1` (avoid spaces in the path)

### Step 2: Build OMNeT++

1. Open the extracted folder and run `mingwenv.cmd` — this opens the OMNeT++ terminal
2. In the terminal, run:
   ```bash
   ./configure
   make -j4
   ```
3. Wait for the build to complete (can take 15–30 minutes)
4. Verify by running:
   ```bash
   omnetpp
   ```
   This should open the OMNeT++ IDE.

### Step 3: Download and Build INET 4.4

1. Go to [https://inet.omnetpp.org/Download.html](https://inet.omnetpp.org/Download.html)
2. Download **INET 4.4** (the `.tgz` or `.zip` file)
3. Extract to a location like `D:\Omnet\inet4.4`
4. In the OMNeT++ IDE:
   - **File → Import → General → Existing Projects into Workspace**
   - Browse to `D:\Omnet\inet4.4` and import it
5. Right-click the `inet4.4` project → **Build Project**
6. Wait for the build (can take 20–40 minutes)
7. Verify the build completed without errors in the Console view

### Step 4: Import VanetSimulation Project

1. Clone or download this repository
2. In the OMNeT++ IDE:
   - **File → Import → General → Existing Projects into Workspace**
   - Browse to the `VanetSimulation/` folder and import it
3. Set INET as a project dependency:
   - Right-click `VanetSimulation` → **Properties → Project References**
   - Check `inet4.4` (or whatever your INET project is named)
   - Click **Apply and Close**

### Step 5: Install Python Dependencies

Open a terminal (PowerShell or Command Prompt) and run:
```bash
pip install pandas matplotlib numpy
```

### Step 6: Run Your First Simulation

1. In the OMNeT++ IDE, open `omnetpp.ini` from the VanetSimulation project
2. Right-click `omnetpp.ini` → **Run As → OMNeT++ Simulation**
3. In the dialog that appears:
   - Select config: **AODV**
   - Run number: **0**
   - Click **OK**
4. If a dialog about NED path appears, click **Proceed**
5. In the Qtenv window, click the **Express Run** button (▶▶▶ fast-forward icon)
6. Wait for the simulation to finish (time reaches 300s)
7. Close the Qtenv window

Repeat for **DSDV** and **GPSR** configs.

### Step 7: Generate Comparison Graphs

Open a terminal in the `VanetSimulation/` directory and run:
```bash
py -3 analyze_results.py --results-dir results --output-dir graphs
```

Your comparison graphs will be saved in the `graphs/` folder.

---

## Project Structure

```
VanetSimulation/
├── package.ned            # NED package declaration (vanetsimulation)
├── VanetNetwork.ned       # Network topology: 25 mobile nodes + radio medium
├── omnetpp.ini            # Simulation configs (AODV / DSDV / GPSR)
├── analyze_results.py     # Python script for parsing results & generating graphs
├── .gitignore             # Excludes large result/build files from Git
├── README.md              # This file
├── results/               # Simulation output files (.sca, .vec) — generated at runtime
│   ├── AODV-0.sca
│   ├── DSDV-0.sca
│   └── GPSR-0.sca
└── graphs/                # Generated comparison graphs
    ├── pdr_comparison.png
    ├── delay_comparison.png
    ├── throughput_comparison.png
    ├── combined_comparison.png    # Full dashboard with radar chart + summary table
    └── summary_results.txt
```

### File Descriptions

| File                | Purpose                                                                         |
|---------------------|---------------------------------------------------------------------------------|
| `package.ned`       | Declares the NED package name (`vanetsimulation`)                               |
| `VanetNetwork.ned`  | Defines the network: 25 mobile nodes with car icons, radio medium, configurator |
| `omnetpp.ini`       | All simulation parameters and three routing protocol configurations             |
| `analyze_results.py`| Parses `.sca` files, computes PDR/delay/throughput, generates dark-themed graphs |

---

## Running the Simulation

### Using the OMNeT++ IDE (GUI Mode)

1. Right-click `omnetpp.ini` → **Run As → OMNeT++ Simulation**
2. Select the desired config:
   - **AODV** — Reactive routing
   - **DSDV** — Proactive routing
   - **GPSR** — Geographic routing
3. Click **Express Run** (▶▶▶) and wait for completion

### Using Command Line (Faster for Batch Runs)

From the OMNeT++ terminal (`mingwenv.cmd`):

```bash
# Run AODV
./VanetSimulation -u Cmdenv -c AODV -r 0

# Run DSDV
./VanetSimulation -u Cmdenv -c DSDV -r 0

# Run GPSR
./VanetSimulation -u Cmdenv -c GPSR -r 0
```

### How Protocol Switching Works

Each config in `omnetpp.ini` only overrides the **node type** — all other parameters are shared:

```ini
[Config AODV]
VanetNetwork.host[*].typename = "AodvRouter"

[Config DSDV]
VanetNetwork.host[*].typename = "DsdvRouter"

[Config GPSR]
VanetNetwork.host[*].typename = "GpsrRouter"
```

---

## Simulation Parameters

### Network
| Parameter        | Value         | Description                          |
|------------------|---------------|--------------------------------------|
| Nodes            | 25            | Mobile wireless nodes (car icons)    |
| Area             | 1000m × 1000m | Simulation constraint area           |
| Duration         | 300 seconds   | Total simulation time                |
| Warmup           | 30 seconds    | Statistics excluded before this      |

### Mobility (RandomWaypointMobility)
| Parameter        | Value              | Description                        |
|------------------|--------------------|-------------------------------------|
| Speed            | 10–25 m/s          | Uniform random (36–90 km/h)        |
| Wait time        | 0–2 seconds        | Pause at each waypoint             |
| Z-axis           | 0m (constrained)   | 2D movement only                   |

### Wireless (IEEE 802.11)
| Parameter        | Value                          | Description                  |
|------------------|--------------------------------|------------------------------|
| Standard         | 802.11                         | Ad-hoc mode                  |
| Tx Power         | 20 mW                          | ~250m communication range   |
| Radio Medium     | Ieee80211ScalarRadioMedium     | Detailed channel model       |

### Traffic (UDP)
| Parameter        | Value           | Description                          |
|------------------|-----------------|--------------------------------------|
| Sender App       | UdpBasicApp     | Sends to random destinations         |
| Receiver App     | UdpSink         | Listens on port 5000                 |
| Packet Size      | 512 bytes       | Per-packet payload                   |
| Send Interval    | exponential(1s) | ~1 packet/sec per node               |

### Protocol-Specific Parameters

| Protocol | Parameter           | Value  | Description                              |
|----------|---------------------|--------|------------------------------------------|
| DSDV     | helloInterval       | 5s     | Routing table broadcast frequency        |
| DSDV     | routeLifetime       | 5s     | Route entry validity duration            |
| GPSR     | beaconInterval      | 5s     | Position broadcast frequency             |
| GPSR     | neighborValidity    | 15s    | Neighbor entry TTL                       |
| GPSR     | planarizationMode   | GG     | Gabriel Graph for perimeter routing      |
| GPSR     | outputInterface     | wlan0  | Wireless interface for forwarding        |

---

## Extracting Results & Generating Graphs

### Option 1: Direct .sca Parsing (Recommended)

After running all three simulations, result files appear in `results/`:
```
results/
├── AODV-0.sca
├── AODV-0.vec
├── DSDV-0.sca
├── DSDV-0.vec
├── GPSR-0.sca
└── GPSR-0.vec
```

Run the analysis:
```bash
py -3 analyze_results.py --results-dir results --output-dir graphs
```

### Option 2: CSV Export via opp_scavetool

```bash
opp_scavetool export -o results.csv results/*.sca
py -3 analyze_results.py --csv results.csv --output-dir graphs
```

### Option 3: Demo Mode (No Simulation Needed)

Preview sample graphs with synthetic data:
```bash
py -3 analyze_results.py --demo
```

### Generated Output

| File                       | Description                                                    |
|----------------------------|----------------------------------------------------------------|
| `pdr_comparison.png`       | Packet Delivery Ratio bar chart (dark theme)                   |
| `delay_comparison.png`     | End-to-End Delay bar chart                                     |
| `throughput_comparison.png`| Throughput bar chart                                           |
| `combined_comparison.png`  | Full dashboard: 3 bar charts + radar chart + summary table     |
| `summary_results.txt`      | Text table with numerical results                             |

---

## Results

Performance comparison from our simulation runs:

| Metric                    | AODV (Reactive) | DSDV (Proactive) | GPSR (Geographic) |
|---------------------------|-----------------|------------------|-------------------|
| **Packet Delivery Ratio** | 98.66%          | **98.95%**       | 96.69%            |
| **Avg End-to-End Delay**  | 0.5475 ms       | 0.3668 ms        | **0.2934 ms**     |
| **Throughput**            | 100.04 kbps     | **100.70 kbps**  | 97.69 kbps        |
| Packets Sent              | 6436            | 6460             | 6413              |
| Packets Received          | 6350            | 6392             | 6201              |

**Key Observations:**
- **DSDV** achieves the highest PDR and throughput — proactive route tables mean routes are always ready
- **GPSR** has the lowest delay — geographic forwarding avoids route discovery latency
- **AODV** has the highest delay — reactive route discovery adds overhead per new destination
- **GPSR** has the lowest PDR — position-based forwarding can fail in sparse areas or voids

---

## Troubleshooting

### Common Issues

| Issue                                          | Solution                                                                  |
|------------------------------------------------|---------------------------------------------------------------------------|
| `Module type 'AodvRouter' not found`           | Ensure INET 4.4 is in Project References and fully built                  |
| `Module type 'DsdvRouter' not found`           | Same as above — DsdvRouter is built-in to INET 4.4                        |
| `Module type 'GpsrRouter' not found`           | Same as above — GpsrRouter is built-in to INET 4.4                        |
| `NED type not found: IntegratedVisualizer`     | Check import path: `inet.visualizer.common.IntegratedVisualizer`          |
| `NED type not found: Ieee80211ScalarRadioMedium`| For INET 4.4: `inet.physicallayer.ieee80211.packetlevel.Ieee80211ScalarRadioMedium` |
| `result-recording-modes` crash on OMNeT++ 6.1  | Use `default` instead of `all` — already fixed in this project            |
| Z-axis NaN error in mobility                   | Set `constraintAreaMinZ=0m` and `constraintAreaMaxZ=0m` — already fixed   |
| No `.sca` files generated                      | Ensure simulation ran to completion (300s) without errors                  |
| Python `ModuleNotFoundError`                   | Run: `pip install pandas matplotlib numpy`                                |
| `.vec`/`.sca` files too large for GitHub        | Already excluded in `.gitignore` — re-run simulations locally             |

### INET Version Compatibility

This project is configured for **INET 4.4**. If using a different version, the NED import paths may differ:

```ned
// INET 4.2–4.4 (used in this project):
import inet.physicallayer.ieee80211.packetlevel.Ieee80211ScalarRadioMedium;
import inet.visualizer.common.IntegratedVisualizer;

// INET 4.5+:
import inet.physicallayer.wireless.ieee80211.packetlevel.Ieee80211ScalarRadioMedium;
import inet.visualizer.common.IntegratedVisualizer;
```

### Tips

- **Start with GUI mode** (Qtenv) to visually verify nodes are moving and communicating
- **Use Express Run** (▶▶▶) for faster simulation — don't use normal play
- **Delete old results** before re-running a config, or use different run numbers
- **Check the Console** in OMNeT++ IDE for error details if simulation crashes

---

## References

- [OMNeT++ 6.1 Documentation](https://doc.omnetpp.org/)
- [INET 4.4 Framework Manual](https://inet.omnetpp.org/docs/)
- [INET AODV Module](https://inet.omnetpp.org/docs/users-guide/ch-routing.html)
- [RFC 3561 — AODV Specification](https://www.rfc-editor.org/rfc/rfc3561)
- [DSDV — Perkins & Bhagwat, 1994](https://doi.org/10.1145/190314.190336)
- [GPSR — Karp & Kung, 2000](https://doi.org/10.1145/345910.345953)

---

## License

This project is provided for educational and research purposes.
INET Framework is licensed under LGPL.
