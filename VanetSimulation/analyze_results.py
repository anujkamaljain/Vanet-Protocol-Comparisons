#!/usr/bin/env python3
"""
==============================================================================
VANET Routing Protocol Comparison — Results Analysis Script
==============================================================================
Parses OMNeT++/INET simulation result files (.sca and .vec) and generates
comparison graphs for AODV vs OLSR routing protocols.

Metrics analyzed:
  1. Packet Delivery Ratio (PDR)
  2. Average End-to-End Delay
  3. Throughput

Usage:
  python analyze_results.py
  python analyze_results.py --results-dir ./results
  python analyze_results.py --results-dir ./results --output-dir ./graphs

Prerequisites:
  pip install pandas matplotlib numpy

Alternative (using OMNeT++ scavetool):
  If direct .sca parsing fails, export results to CSV first:
    opp_scavetool export -o results.csv results/*.sca
  Then run:
    python analyze_results.py --csv results.csv
==============================================================================
"""

import os
import re
import sys
import glob
import argparse
from pathlib import Path
from collections import defaultdict

try:
    import pandas as pd
    import numpy as np
    import matplotlib.pyplot as plt
    import matplotlib
    import matplotlib.patheffects as pe
    matplotlib.use('Agg')  # Non-interactive backend for saving plots
except ImportError as e:
    print(f"Missing dependency: {e}")
    print("Install required packages: pip install pandas matplotlib numpy")
    sys.exit(1)


# ==============================================================================
# .sca File Parser
# ==============================================================================

def parse_sca_file(filepath):
    """
    Parse an OMNeT++ scalar results file (.sca).

    The .sca file format (text-based) contains lines like:
        version 3
        run AODV-0-20240101-120000-1234
        attr configname AODV
        ...
        scalar <module> <name> <value>
        statistic <module> <name>
        field count <value>
        field mean <value>
        ...

    Returns:
        dict: {
            'config': str,          # Configuration name (e.g., 'AODV')
            'run': str,             # Run identifier
            'runnum': int,          # Run number
            'scalars': list[dict],  # List of {module, name, value}
            'statistics': list[dict] # List of {module, name, fields}
        }
    """
    result = {
        'config': '',
        'run': '',
        'runnum': 0,
        'scalars': [],
        'statistics': [],
        'attrs': {}
    }

    current_stat = None

    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()

                if not line or line.startswith('#'):
                    continue

                # Parse run identifier
                if line.startswith('run '):
                    result['run'] = line[4:].strip()

                # Parse attributes
                elif line.startswith('attr '):
                    parts = line.split(None, 2)
                    if len(parts) >= 3:
                        key, value = parts[1], parts[2]
                        result['attrs'][key] = value
                        if key == 'configname':
                            result['config'] = value
                        elif key == 'runnumber':
                            result['runnum'] = int(value)

                # Parse scalar values
                elif line.startswith('scalar '):
                    current_stat = None
                    parts = line.split(None, 3)
                    if len(parts) >= 4:
                        module = parts[1]
                        name = parts[2]
                        try:
                            value = float(parts[3])
                        except ValueError:
                            value = 0.0
                        result['scalars'].append({
                            'module': module,
                            'name': name,
                            'value': value
                        })

                # Parse statistic blocks
                elif line.startswith('statistic '):
                    parts = line.split(None, 2)
                    if len(parts) >= 3:
                        current_stat = {
                            'module': parts[1],
                            'name': parts[2],
                            'fields': {}
                        }
                        result['statistics'].append(current_stat)

                # Parse fields within a statistic block
                elif line.startswith('field ') and current_stat is not None:
                    parts = line.split(None, 2)
                    if len(parts) >= 3:
                        try:
                            current_stat['fields'][parts[1]] = float(parts[2])
                        except ValueError:
                            current_stat['fields'][parts[1]] = parts[2]

    except FileNotFoundError:
        print(f"  [WARNING] File not found: {filepath}")
    except Exception as e:
        print(f"  [WARNING] Error parsing {filepath}: {e}")

    return result


def parse_csv_results(csv_path):
    """
    Parse results exported by opp_scavetool in CSV format.

    Command to generate CSV:
        opp_scavetool export -o results.csv results/*.sca

    Returns:
        pandas.DataFrame with columns: run, type, module, name, value, ...
    """
    try:
        df = pd.read_csv(csv_path)
        return df
    except Exception as e:
        print(f"Error reading CSV file: {e}")
        return None


# ==============================================================================
# Metrics Calculation
# ==============================================================================

def extract_metrics_from_sca(sca_data):
    """
    Extract PDR, delay, and throughput metrics from parsed .sca data.

    Returns:
        dict: {
            'total_sent': int,
            'total_received': int,
            'pdr': float (0-100%),
            'avg_delay': float (seconds),
            'throughput_bps': float (bits per second)
        }
    """
    metrics = {
        'total_sent': 0,
        'total_received': 0,
        'pdr': 0.0,
        'avg_delay': 0.0,
        'avg_delay_ms': 0.0,
        'throughput_bps': 0.0,
        'throughput_kbps': 0.0
    }

    # --- Extract packet counts ---
    for scalar in sca_data['scalars']:
        name = scalar['name']
        value = scalar['value']
        module = scalar['module']

        # Count sent packets (from UdpBasicApp — app[0])
        if 'app[0]' in module and 'packetSent:count' in name:
            metrics['total_sent'] += int(value)

        # Count received packets (from UdpSink — app[1])
        elif 'app[1]' in module and 'packetReceived:count' in name:
            metrics['total_received'] += int(value)

    # --- Extract delay statistics ---
    for stat in sca_data['statistics']:
        if 'endToEndDelay' in stat['name']:
            if 'mean' in stat['fields']:
                mean_delay = stat['fields']['mean']
                if isinstance(mean_delay, (int, float)) and not np.isnan(mean_delay):
                    metrics['avg_delay'] = mean_delay

    # Also check scalars for delay (some INET versions record it differently)
    delay_values = []
    for scalar in sca_data['scalars']:
        if 'endToEndDelay' in scalar['name'] and 'mean' in scalar['name']:
            if scalar['value'] > 0:
                delay_values.append(scalar['value'])

    if delay_values and metrics['avg_delay'] == 0:
        metrics['avg_delay'] = np.mean(delay_values)

    # --- Extract throughput ---
    throughput_values = []
    for scalar in sca_data['scalars']:
        if 'app[1]' in scalar['module'] and 'throughput' in scalar['name']:
            if scalar['value'] > 0:
                throughput_values.append(scalar['value'])

    if throughput_values:
        metrics['throughput_bps'] = np.mean(throughput_values)

    # If throughput not directly available, estimate from received data
    if metrics['throughput_bps'] == 0 and metrics['total_received'] > 0:
        # Assuming 512 bytes per packet, over (300 - 30) seconds of active time
        sim_duration = 260  # 290s (stop) - 30s (start) ≈ 260s active
        metrics['throughput_bps'] = (metrics['total_received'] * 512 * 8) / sim_duration

    # --- Calculate derived metrics ---
    if metrics['total_sent'] > 0:
        metrics['pdr'] = (metrics['total_received'] / metrics['total_sent']) * 100.0
    metrics['avg_delay_ms'] = metrics['avg_delay'] * 1000.0
    metrics['throughput_kbps'] = metrics['throughput_bps'] / 1000.0

    return metrics


# ==============================================================================
# Graph Generation
# ==============================================================================

def setup_plot_style():
    """Configure matplotlib for modern, publication-quality plots."""
    plt.rcParams.update({
        'figure.figsize': (10, 7),
        'figure.dpi': 200,
        'figure.facecolor': '#0d1117',
        'axes.facecolor': '#161b22',
        'axes.edgecolor': '#30363d',
        'axes.labelcolor': '#e6edf3',
        'axes.titlesize': 16,
        'axes.labelsize': 13,
        'axes.grid': True,
        'grid.color': '#21262d',
        'grid.alpha': 0.6,
        'grid.linestyle': '--',
        'text.color': '#e6edf3',
        'xtick.color': '#8b949e',
        'ytick.color': '#8b949e',
        'font.size': 12,
        'font.family': 'sans-serif',
        'legend.fontsize': 11,
        'legend.facecolor': '#161b22',
        'legend.edgecolor': '#30363d',
        'savefig.bbox': 'tight',
        'savefig.pad_inches': 0.3,
        'savefig.facecolor': '#0d1117',
    })


# Protocol color palette — vibrant, distinct, gradient-ready
PROTOCOL_COLORS = {
    'AODV':  {'bar': '#58a6ff', 'edge': '#1f6feb', 'glow': '#1f6feb40'},
    'DSDV':  {'bar': '#f0883e', 'edge': '#d18616', 'glow': '#d1861640'},
    'GPSR':  {'bar': '#3fb950', 'edge': '#238636', 'glow': '#23863640'},
    'DYMO':  {'bar': '#bc8cff', 'edge': '#8b5cf6', 'glow': '#8b5cf640'},
    'OLSR':  {'bar': '#f778ba', 'edge': '#db61a2', 'glow': '#db61a240'},
}
DEFAULT_COLORS = ['#58a6ff', '#f0883e', '#3fb950', '#bc8cff', '#f778ba']

PROTOCOL_LABELS = {
    'AODV': 'AODV\n(Reactive)',
    'DSDV': 'DSDV\n(Proactive)',
    'GPSR': 'GPSR\n(Geographic)',
    'DYMO': 'DYMO\n(Reactive)',
    'OLSR': 'OLSR\n(Proactive)',
}


def _get_colors(protocols):
    """Get consistent colors for each protocol."""
    bar_colors = []
    edge_colors = []
    for p in protocols:
        if p in PROTOCOL_COLORS:
            bar_colors.append(PROTOCOL_COLORS[p]['bar'])
            edge_colors.append(PROTOCOL_COLORS[p]['edge'])
        else:
            idx = len(bar_colors) % len(DEFAULT_COLORS)
            bar_colors.append(DEFAULT_COLORS[idx])
            edge_colors.append(DEFAULT_COLORS[idx])
    return bar_colors, edge_colors


def _get_labels(protocols):
    """Get descriptive protocol labels."""
    return [PROTOCOL_LABELS.get(p, p) for p in protocols]


def _add_watermark(fig):
    """Add a subtle watermark/footer."""
    fig.text(0.99, 0.01, 'VanetSimulation • OMNeT++ / INET 4.4',
             ha='right', va='bottom', fontsize=8, color='#484f58',
             fontstyle='italic')


def _highlight_best(ax, bars, values, higher_is_better=True):
    """Highlight the best-performing bar with a 'BEST' label."""
    best_idx = np.argmax(values) if higher_is_better else np.argmin(values)
    bar = bars[best_idx]
    # Add a bright border on the best bar
    bar.set_edgecolor('#f0c000')
    bar.set_linewidth(3)
    # Add 'BEST' label above the value
    y_top = bar.get_height()
    ax.annotate('BEST', xy=(bar.get_x() + bar.get_width()/2., y_top),
                xytext=(0, 35), textcoords='offset points',
                ha='center', va='bottom', fontsize=11, fontweight='bold',
                color='#f0c000',
                bbox=dict(boxstyle='round,pad=0.3', facecolor='#f0c00025',
                          edgecolor='#f0c000', linewidth=1.5))


def plot_pdr_comparison(protocol_metrics, output_dir):
    """Generate premium Packet Delivery Ratio comparison chart."""
    fig, ax = plt.subplots(figsize=(10, 7))

    protocols = list(protocol_metrics.keys())
    labels = _get_labels(protocols)
    bar_colors, edge_colors = _get_colors(protocols)

    pdr_means = []
    pdr_stds = []
    for proto in protocols:
        pdrs = [m['pdr'] for m in protocol_metrics[proto]]
        pdr_means.append(np.mean(pdrs))
        pdr_stds.append(np.std(pdrs) if len(pdrs) > 1 else 0)

    x = np.arange(len(protocols))
    bars = ax.bar(x, pdr_means, yerr=pdr_stds, capsize=6, width=0.55,
                  color=bar_colors, edgecolor=edge_colors,
                  linewidth=2, alpha=0.9, zorder=5,
                  error_kw={'ecolor': '#8b949e', 'capthick': 1.5, 'linewidth': 1.5})

    # Value labels above bars
    for bar, mean, std in zip(bars, pdr_means, pdr_stds):
        y_pos = bar.get_height() + std + 1.5
        ax.text(bar.get_x() + bar.get_width()/2., y_pos,
                f'{mean:.2f}%', ha='center', va='bottom',
                fontweight='bold', fontsize=14, color='#e6edf3')

    _highlight_best(ax, bars, pdr_means, higher_is_better=True)

    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=12, fontweight='bold')
    ax.set_ylabel('Packet Delivery Ratio (%)', fontsize=13, fontweight='bold')
    ax.set_title('Packet Delivery Ratio', fontsize=18, fontweight='bold',
                 pad=20, color='#e6edf3')
    ax.set_ylim(0, 115)
    ax.axhline(y=100, color='#3fb950', linestyle='--', alpha=0.4, label='Ideal (100%)')
    ax.legend(loc='lower right', framealpha=0.8)
    _add_watermark(fig)

    filepath = os.path.join(output_dir, 'pdr_comparison.png')
    plt.savefig(filepath)
    plt.close()
    print(f"  [OK] Saved: {filepath}")


def plot_delay_comparison(protocol_metrics, output_dir):
    """Generate premium End-to-End Delay comparison chart."""
    fig, ax = plt.subplots(figsize=(10, 7))

    protocols = list(protocol_metrics.keys())
    labels = _get_labels(protocols)
    bar_colors, edge_colors = _get_colors(protocols)

    delay_means = []
    delay_stds = []
    for proto in protocols:
        delays = [m['avg_delay_ms'] for m in protocol_metrics[proto]]
        delay_means.append(np.mean(delays))
        delay_stds.append(np.std(delays) if len(delays) > 1 else 0)

    x = np.arange(len(protocols))
    bars = ax.bar(x, delay_means, yerr=delay_stds, capsize=6, width=0.55,
                  color=bar_colors, edgecolor=edge_colors,
                  linewidth=2, alpha=0.9, zorder=5,
                  error_kw={'ecolor': '#8b949e', 'capthick': 1.5, 'linewidth': 1.5})

    # Value labels above bars
    max_val = max(delay_means) if delay_means else 1
    for bar, mean, std in zip(bars, delay_means, delay_stds):
        y_pos = bar.get_height() + std + max_val * 0.03
        ax.text(bar.get_x() + bar.get_width()/2., y_pos,
                f'{mean:.4f} ms', ha='center', va='bottom',
                fontweight='bold', fontsize=13, color='#e6edf3')

    _highlight_best(ax, bars, delay_means, higher_is_better=False)

    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=12, fontweight='bold')
    ax.set_ylabel('Average End-to-End Delay (ms)', fontsize=13, fontweight='bold')
    ax.set_title('Average End-to-End Delay', fontsize=18, fontweight='bold',
                 pad=20, color='#e6edf3')
    ax.set_ylim(0, max(delay_means) * 1.6 if delay_means else 1)
    _add_watermark(fig)

    filepath = os.path.join(output_dir, 'delay_comparison.png')
    plt.savefig(filepath)
    plt.close()
    print(f"  [OK] Saved: {filepath}")


def plot_throughput_comparison(protocol_metrics, output_dir):
    """Generate premium Throughput comparison chart."""
    fig, ax = plt.subplots(figsize=(10, 7))

    protocols = list(protocol_metrics.keys())
    labels = _get_labels(protocols)
    bar_colors, edge_colors = _get_colors(protocols)

    tp_means = []
    tp_stds = []
    for proto in protocols:
        tps = [m['throughput_kbps'] for m in protocol_metrics[proto]]
        tp_means.append(np.mean(tps))
        tp_stds.append(np.std(tps) if len(tps) > 1 else 0)

    x = np.arange(len(protocols))
    bars = ax.bar(x, tp_means, yerr=tp_stds, capsize=6, width=0.55,
                  color=bar_colors, edgecolor=edge_colors,
                  linewidth=2, alpha=0.9, zorder=5,
                  error_kw={'ecolor': '#8b949e', 'capthick': 1.5, 'linewidth': 1.5})

    # Value labels above bars
    max_val = max(tp_means) if tp_means else 1
    for bar, mean, std in zip(bars, tp_means, tp_stds):
        y_pos = bar.get_height() + std + max_val * 0.03
        ax.text(bar.get_x() + bar.get_width()/2., y_pos,
                f'{mean:.2f} kbps', ha='center', va='bottom',
                fontweight='bold', fontsize=13, color='#e6edf3')

    _highlight_best(ax, bars, tp_means, higher_is_better=True)

    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=12, fontweight='bold')
    ax.set_ylabel('Throughput (kbps)', fontsize=13, fontweight='bold')
    ax.set_title('Network Throughput', fontsize=18, fontweight='bold',
                 pad=20, color='#e6edf3')
    ax.set_ylim(0, max(tp_means) * 1.4 if tp_means else 100)
    _add_watermark(fig)

    filepath = os.path.join(output_dir, 'throughput_comparison.png')
    plt.savefig(filepath)
    plt.close()
    print(f"  [OK] Saved: {filepath}")


def plot_combined_summary(protocol_metrics, output_dir):
    """Generate a premium combined dashboard with all metrics + radar chart."""
    fig = plt.figure(figsize=(22, 14))

    # Create a 2x3 grid: top row = 3 bar charts, bottom row = radar + summary table
    gs = fig.add_gridspec(2, 3, hspace=0.35, wspace=0.3,
                          height_ratios=[1, 1])

    protocols = list(protocol_metrics.keys())
    labels = _get_labels(protocols)
    bar_colors, edge_colors = _get_colors(protocols)

    # ======================== TOP ROW: BAR CHARTS ========================

    # --- PDR ---
    ax1 = fig.add_subplot(gs[0, 0])
    pdr_means = [np.mean([m['pdr'] for m in protocol_metrics[p]]) for p in protocols]
    x = np.arange(len(protocols))
    bars = ax1.bar(x, pdr_means, width=0.5, color=bar_colors,
                   edgecolor=edge_colors, linewidth=1.5, alpha=0.9, zorder=5)
    for bar, mean in zip(bars, pdr_means):
        ax1.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 1.5,
                 f'{mean:.2f}%', ha='center', va='bottom', fontsize=11,
                 fontweight='bold', color='#e6edf3')
    ax1.set_xticks(x)
    ax1.set_xticklabels([p for p in protocols], fontsize=11, fontweight='bold')
    ax1.set_ylabel('PDR (%)', fontweight='bold')
    ax1.set_title('Packet Delivery Ratio', fontsize=14, fontweight='bold', pad=12)
    ax1.set_ylim(0, 110)
    ax1.axhline(y=100, color='#3fb950', linestyle='--', alpha=0.3)

    # --- Delay ---
    ax2 = fig.add_subplot(gs[0, 1])
    delay_means = [np.mean([m['avg_delay_ms'] for m in protocol_metrics[p]]) for p in protocols]
    bars = ax2.bar(x, delay_means, width=0.5, color=bar_colors,
                   edgecolor=edge_colors, linewidth=1.5, alpha=0.9, zorder=5)
    max_d = max(delay_means) if delay_means else 1
    for bar, mean in zip(bars, delay_means):
        ax2.text(bar.get_x() + bar.get_width()/2., bar.get_height() + max_d * 0.04,
                 f'{mean:.4f}', ha='center', va='bottom', fontsize=11,
                 fontweight='bold', color='#e6edf3')
    ax2.set_xticks(x)
    ax2.set_xticklabels([p for p in protocols], fontsize=11, fontweight='bold')
    ax2.set_ylabel('Delay (ms)', fontweight='bold')
    ax2.set_title('End-to-End Delay', fontsize=14, fontweight='bold', pad=12)
    ax2.set_ylim(0, max_d * 1.5)

    # --- Throughput ---
    ax3 = fig.add_subplot(gs[0, 2])
    tp_means = [np.mean([m['throughput_kbps'] for m in protocol_metrics[p]]) for p in protocols]
    bars = ax3.bar(x, tp_means, width=0.5, color=bar_colors,
                   edgecolor=edge_colors, linewidth=1.5, alpha=0.9, zorder=5)
    max_t = max(tp_means) if tp_means else 1
    for bar, mean in zip(bars, tp_means):
        ax3.text(bar.get_x() + bar.get_width()/2., bar.get_height() + max_t * 0.03,
                 f'{mean:.1f}', ha='center', va='bottom', fontsize=11,
                 fontweight='bold', color='#e6edf3')
    ax3.set_xticks(x)
    ax3.set_xticklabels([p for p in protocols], fontsize=11, fontweight='bold')
    ax3.set_ylabel('Throughput (kbps)', fontweight='bold')
    ax3.set_title('Throughput', fontsize=14, fontweight='bold', pad=12)
    ax3.set_ylim(0, max_t * 1.4)

    # ======================== BOTTOM ROW ========================

    # --- Radar Chart ---
    ax4 = fig.add_subplot(gs[1, 0:2], polar=True)
    categories = ['PDR (%)', 'Throughput\n(kbps)', 'Low Delay\nScore']

    # Normalize metrics to 0-100 scale for radar
    max_delay = max(delay_means) if delay_means else 1
    angles = np.linspace(0, 2 * np.pi, len(categories), endpoint=False).tolist()
    angles += angles[:1]  # Close the polygon

    for i, proto in enumerate(protocols):
        pdr_norm = pdr_means[i]  # Already 0-100
        tp_norm = (tp_means[i] / max(tp_means) * 100) if max(tp_means) > 0 else 0
        delay_norm = ((max_delay - delay_means[i]) / max_delay * 100) if max_delay > 0 else 0

        values = [pdr_norm, tp_norm, delay_norm]
        values += values[:1]

        color = bar_colors[i]
        ax4.plot(angles, values, 'o-', linewidth=2.5, label=proto, color=color, markersize=8)
        ax4.fill(angles, values, alpha=0.15, color=color)

    ax4.set_xticks(angles[:-1])
    ax4.set_xticklabels(categories, fontsize=11, fontweight='bold', color='#e6edf3')
    ax4.set_ylim(0, 110)
    ax4.set_title('Protocol Comparison Radar', fontsize=14, fontweight='bold',
                  pad=25, color='#e6edf3')
    ax4.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1), framealpha=0.8)
    ax4.set_facecolor('#161b22')
    ax4.spines['polar'].set_color('#30363d')
    ax4.tick_params(colors='#8b949e')
    ax4.yaxis.grid(color='#21262d', alpha=0.6)
    ax4.xaxis.grid(color='#30363d', alpha=0.6)

    # --- Summary Table ---
    ax5 = fig.add_subplot(gs[1, 2])
    ax5.axis('off')

    table_data = []
    for i, proto in enumerate(protocols):
        table_data.append([
            proto,
            f'{pdr_means[i]:.2f}%',
            f'{delay_means[i]:.4f} ms',
            f'{tp_means[i]:.2f} kbps'
        ])

    col_labels = ['Protocol', 'PDR', 'Delay', 'Throughput']
    table = ax5.table(cellText=table_data, colLabels=col_labels,
                      cellLoc='center', loc='center',
                      colColours=['#21262d'] * 4)

    table.auto_set_font_size(False)
    table.set_fontsize(12)
    table.scale(1.0, 2.0)

    # Style the table
    for (row, col), cell in table.get_celld().items():
        cell.set_edgecolor('#30363d')
        if row == 0:
            cell.set_facecolor('#1f6feb')
            cell.set_text_props(color='white', fontweight='bold', fontsize=11)
        else:
            cell.set_facecolor('#161b22')
            cell.set_text_props(color='#e6edf3', fontsize=11)
            # Highlight best values
            if col == 1:  # PDR - highest is best
                if table_data[row-1][1] == max(table_data, key=lambda r: float(r[1].replace('%','')))[1]:
                    cell.set_text_props(color='#3fb950', fontweight='bold', fontsize=12)
            elif col == 2:  # Delay - lowest is best
                if table_data[row-1][2] == min(table_data, key=lambda r: float(r[2].replace(' ms','')))[2]:
                    cell.set_text_props(color='#3fb950', fontweight='bold', fontsize=12)
            elif col == 3:  # Throughput - highest is best
                if table_data[row-1][3] == max(table_data, key=lambda r: float(r[3].replace(' kbps','')))[3]:
                    cell.set_text_props(color='#3fb950', fontweight='bold', fontsize=12)

    ax5.set_title('Summary Table', fontsize=14, fontweight='bold',
                  pad=20, color='#e6edf3')

    # Main title
    fig.suptitle('VANET Routing Protocol Performance Dashboard',
                 fontsize=22, fontweight='bold', color='#e6edf3', y=0.98)
    fig.text(0.5, 0.95, 'Simulation: 25 nodes • 300s duration • RandomWaypointMobility (36–90 km/h)',
             ha='center', fontsize=11, color='#8b949e', fontstyle='italic')
    _add_watermark(fig)

    filepath = os.path.join(output_dir, 'combined_comparison.png')
    plt.savefig(filepath, dpi=200)
    plt.close()
    print(f"  [OK] Saved: {filepath}")



def generate_summary_table(protocol_metrics, output_dir):
    """
    Generate a text summary table and save to file.
    """
    lines = []
    lines.append("=" * 75)
    lines.append("VANET Routing Protocol Comparison — Summary Results")
    lines.append("=" * 75)
    lines.append("")
    lines_header = f"{'Metric':<30}"
    for proto in protocol_metrics:
        lines_header += f" {proto:>15}"
    lines.append(lines_header)
    lines.append("-" * 75)

    # PDR
    row = f"{'Packet Delivery Ratio (%)':<30}"
    for proto in protocol_metrics:
        mean = np.mean([m['pdr'] for m in protocol_metrics[proto]])
        std = np.std([m['pdr'] for m in protocol_metrics[proto]]) if len(protocol_metrics[proto]) > 1 else 0
        row += f" {mean:>10.2f} ±{std:>3.2f}"
    lines.append(row)

    # Delay
    row = f"{'Avg End-to-End Delay (ms)':<30}"
    for proto in protocol_metrics:
        mean = np.mean([m['avg_delay_ms'] for m in protocol_metrics[proto]])
        std = np.std([m['avg_delay_ms'] for m in protocol_metrics[proto]]) if len(protocol_metrics[proto]) > 1 else 0
        row += f" {mean:>10.4f} ±{std:>3.4f}"
    lines.append(row)

    # Throughput
    row = f"{'Throughput (kbps)':<30}"
    for proto in protocol_metrics:
        mean = np.mean([m['throughput_kbps'] for m in protocol_metrics[proto]])
        std = np.std([m['throughput_kbps'] for m in protocol_metrics[proto]]) if len(protocol_metrics[proto]) > 1 else 0
        row += f" {mean:>10.2f} ±{std:>3.2f}"
    lines.append(row)

    # Sent/Received
    row = f"{'Total Packets Sent':<30}"
    for proto in protocol_metrics:
        mean = np.mean([m['total_sent'] for m in protocol_metrics[proto]])
        row += f" {mean:>15.0f}"
    lines.append(row)

    row = f"{'Total Packets Received':<30}"
    for proto in protocol_metrics:
        mean = np.mean([m['total_received'] for m in protocol_metrics[proto]])
        row += f" {mean:>15.0f}"
    lines.append(row)

    lines.append("-" * 75)
    lines.append("")

    # Number of runs
    for proto in protocol_metrics:
        lines.append(f"  {proto}: {len(protocol_metrics[proto])} run(s) analyzed")
    lines.append("")

    summary_text = "\n".join(lines)
    print(summary_text)

    filepath = os.path.join(output_dir, 'summary_results.txt')
    with open(filepath, 'w') as f:
        f.write(summary_text)
    print(f"\n  [OK] Summary saved: {filepath}")


# ==============================================================================
# Main Analysis Pipeline
# ==============================================================================

def analyze_sca_files(results_dir, output_dir):
    """
    Main analysis pipeline: parse .sca files → compute metrics → generate plots.

    Automatically discovers .sca files in the results directory and groups
    them by configuration name (protocol).
    """
    print("=" * 60)
    print("  VANET Routing Protocol — Results Analysis")
    print("=" * 60)
    print(f"\n  Results directory: {results_dir}")
    print(f"  Output directory:  {output_dir}")

    # Discover .sca files
    sca_pattern = os.path.join(results_dir, '*.sca')
    sca_files = sorted(glob.glob(sca_pattern))

    if not sca_files:
        print(f"\n  [ERROR] No .sca files found in: {results_dir}")
        print("  Make sure you've run the simulations first.")
        print("  Expected files like: AODV-0.sca, OLSR-0.sca, etc.")
        print("\n  Alternative: Use --csv flag with exported CSV file:")
        print("    opp_scavetool export -o results.csv results/*.sca")
        print("    python analyze_results.py --csv results.csv")
        sys.exit(1)

    print(f"\n  Found {len(sca_files)} result file(s):")
    for f in sca_files:
        print(f"    - {os.path.basename(f)}")

    # Parse all .sca files and group by protocol
    protocol_metrics = defaultdict(list)

    for filepath in sca_files:
        print(f"\n  Parsing: {os.path.basename(filepath)} ...")
        sca_data = parse_sca_file(filepath)

        config = sca_data['config']
        if not config:
            # Try to infer config from filename (e.g., "AODV-0.sca")
            basename = os.path.basename(filepath)
            match = re.match(r'([A-Za-z]+)', basename)
            config = match.group(1) if match else 'Unknown'

        metrics = extract_metrics_from_sca(sca_data)
        protocol_metrics[config].append(metrics)

        print(f"    Config:    {config}")
        print(f"    Sent:      {metrics['total_sent']}")
        print(f"    Received:  {metrics['total_received']}")
        print(f"    PDR:       {metrics['pdr']:.2f}%")
        print(f"    Delay:     {metrics['avg_delay_ms']:.4f} ms")
        print(f"    Throughput:{metrics['throughput_kbps']:.2f} kbps")

    if len(protocol_metrics) < 1:
        print("\n  [ERROR] No valid results found. Check .sca file format.")
        sys.exit(1)

    # Create output directory
    os.makedirs(output_dir, exist_ok=True)

    # Generate plots
    print(f"\n{'=' * 60}")
    print("  Generating comparison graphs ...")
    print(f"{'=' * 60}\n")

    setup_plot_style()
    plot_pdr_comparison(protocol_metrics, output_dir)
    plot_delay_comparison(protocol_metrics, output_dir)
    plot_throughput_comparison(protocol_metrics, output_dir)
    plot_combined_summary(protocol_metrics, output_dir)
    generate_summary_table(protocol_metrics, output_dir)

    print(f"\n{'=' * 60}")
    print("  Analysis complete!")
    print(f"  Graphs saved to: {output_dir}")
    print(f"{'=' * 60}\n")


def analyze_csv(csv_path, output_dir):
    """
    Alternative analysis pipeline using CSV exported by opp_scavetool.

    Usage:
        opp_scavetool export -o results.csv results/*.sca
        python analyze_results.py --csv results.csv
    """
    print("=" * 60)
    print("  VANET Routing Protocol — CSV Results Analysis")
    print("=" * 60)
    print(f"\n  CSV file:         {csv_path}")
    print(f"  Output directory: {output_dir}")

    df = parse_csv_results(csv_path)
    if df is None or df.empty:
        print("\n  [ERROR] Could not parse CSV file.")
        sys.exit(1)

    print(f"  Records loaded:   {len(df)}")

    # Group by configuration
    protocol_metrics = defaultdict(list)

    # Expected CSV columns from opp_scavetool: run, type, module, name, value
    # The 'run' column contains the config info
    if 'run' in df.columns:
        for run_id in df['run'].unique():
            run_df = df[df['run'] == run_id]

            # Extract config name from run ID (format: "CONFIG-RUNNUM-timestamp-seed")
            match = re.match(r'([A-Za-z]+)', str(run_id))
            config = match.group(1) if match else 'Unknown'

            metrics = {
                'total_sent': 0, 'total_received': 0,
                'pdr': 0.0, 'avg_delay': 0.0, 'avg_delay_ms': 0.0,
                'throughput_bps': 0.0, 'throughput_kbps': 0.0
            }

            # Extract scalars
            scalars = run_df[run_df['type'] == 'scalar'] if 'type' in run_df.columns else run_df

            for _, row in scalars.iterrows():
                module = str(row.get('module', ''))
                name = str(row.get('name', ''))
                value = float(row.get('value', 0))

                if 'app[0]' in module and 'packetSent:count' in name:
                    metrics['total_sent'] += int(value)
                elif 'app[1]' in module and 'packetReceived:count' in name:
                    metrics['total_received'] += int(value)
                elif 'endToEndDelay' in name and 'mean' in name:
                    if value > 0:
                        metrics['avg_delay'] = value

            # Calculate derived metrics
            if metrics['total_sent'] > 0:
                metrics['pdr'] = (metrics['total_received'] / metrics['total_sent']) * 100
            metrics['avg_delay_ms'] = metrics['avg_delay'] * 1000
            if metrics['total_received'] > 0:
                metrics['throughput_bps'] = (metrics['total_received'] * 512 * 8) / 260
            metrics['throughput_kbps'] = metrics['throughput_bps'] / 1000

            protocol_metrics[config].append(metrics)

    if not protocol_metrics:
        print("\n  [ERROR] No protocol data extracted from CSV.")
        sys.exit(1)

    os.makedirs(output_dir, exist_ok=True)

    print(f"\n  Generating comparison graphs ...")
    setup_plot_style()
    plot_pdr_comparison(protocol_metrics, output_dir)
    plot_delay_comparison(protocol_metrics, output_dir)
    plot_throughput_comparison(protocol_metrics, output_dir)
    plot_combined_summary(protocol_metrics, output_dir)
    generate_summary_table(protocol_metrics, output_dir)

    print(f"\n  Analysis complete! Graphs saved to: {output_dir}\n")


# ==============================================================================
# Demo Mode — Generate sample comparison graphs (for testing/preview)
# ==============================================================================

def run_demo():
    """
    Generate demo comparison graphs using synthetic data.
    Useful for testing the script without running the actual simulation.
    """
    print("=" * 60)
    print("  DEMO MODE — Generating sample comparison graphs")
    print("  (Using synthetic data for demonstration)")
    print("=" * 60)

    output_dir = 'graphs'
    os.makedirs(output_dir, exist_ok=True)

    # Simulated metrics (representative values for AODV vs OLSR in VANET)
    protocol_metrics = {
        'AODV': [
            {'pdr': 78.5, 'avg_delay_ms': 45.2, 'throughput_kbps': 95.3,
             'total_sent': 6250, 'total_received': 4906, 'avg_delay': 0.0452,
             'throughput_bps': 95300},
            {'pdr': 76.8, 'avg_delay_ms': 48.1, 'throughput_kbps': 92.1,
             'total_sent': 6300, 'total_received': 4838, 'avg_delay': 0.0481,
             'throughput_bps': 92100},
            {'pdr': 80.2, 'avg_delay_ms': 43.5, 'throughput_kbps': 97.8,
             'total_sent': 6180, 'total_received': 4956, 'avg_delay': 0.0435,
             'throughput_bps': 97800},
        ],
        'OLSR': [
            {'pdr': 85.3, 'avg_delay_ms': 28.7, 'throughput_kbps': 108.5,
             'total_sent': 6250, 'total_received': 5331, 'avg_delay': 0.0287,
             'throughput_bps': 108500},
            {'pdr': 83.9, 'avg_delay_ms': 31.2, 'throughput_kbps': 105.2,
             'total_sent': 6300, 'total_received': 5286, 'avg_delay': 0.0312,
             'throughput_bps': 105200},
            {'pdr': 86.1, 'avg_delay_ms': 27.5, 'throughput_kbps': 110.3,
             'total_sent': 6180, 'total_received': 5321, 'avg_delay': 0.0275,
             'throughput_bps': 110300},
        ]
    }

    setup_plot_style()
    plot_pdr_comparison(protocol_metrics, output_dir)
    plot_delay_comparison(protocol_metrics, output_dir)
    plot_throughput_comparison(protocol_metrics, output_dir)
    plot_combined_summary(protocol_metrics, output_dir)
    generate_summary_table(protocol_metrics, output_dir)

    print(f"\n  Demo graphs saved to: {output_dir}/")
    print("  Run actual simulations and re-run without --demo for real results.\n")


# ==============================================================================
# CLI Entry Point
# ==============================================================================

def main():
    parser = argparse.ArgumentParser(
        description='VANET Routing Protocol Comparison — Results Analyzer',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python analyze_results.py                        # Parse .sca files from ./results/
  python analyze_results.py --results-dir ./results # Specify results directory
  python analyze_results.py --csv results.csv      # Use CSV from opp_scavetool
  python analyze_results.py --demo                 # Generate demo graphs (no sim needed)
  python analyze_results.py --output-dir ./graphs  # Specify output directory for plots
        """
    )

    parser.add_argument('--results-dir', default='results',
                        help='Directory containing .sca result files (default: results/)')
    parser.add_argument('--output-dir', default='graphs',
                        help='Directory to save comparison graphs (default: graphs/)')
    parser.add_argument('--csv', default=None,
                        help='Path to CSV file exported by opp_scavetool')
    parser.add_argument('--demo', action='store_true',
                        help='Generate demo graphs with synthetic data (no simulation needed)')

    args = parser.parse_args()

    if args.demo:
        run_demo()
    elif args.csv:
        analyze_csv(args.csv, args.output_dir)
    else:
        analyze_sca_files(args.results_dir, args.output_dir)


if __name__ == '__main__':
    main()
