#!/usr/bin/env python3
"""Draw measured throughput and its one-hour projection from the benchmark JSON."""
import argparse
import json
from pathlib import Path
import statistics

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', type=Path)
    parser.add_argument('output', type=Path, help='Output basename, without extension')
    args = parser.parse_args()
    data = json.loads(args.results.read_text())
    models = ['base.en', 'small.en']
    colors = ['#147b84', '#b76a31']
    fig, ax = plt.subplots(figsize=(8.8, 4.4), facecolor='#faf8f3')
    ax.set_facecolor('#faf8f3')
    for i, (model, color) in enumerate(zip(models, colors)):
        rates = [r['audio_hours_per_wall_hour'] for r in data['runs'] if r['model'] == model]
        median = statistics.median(rates)
        mins = [60 / rate for rate in rates]
        ax.hlines(i, min(mins), max(mins), color=color, linewidth=4, alpha=.45)
        for offset, minute in zip([-.18, -.07, .07, .18], sorted(mins)):
            ax.scatter(minute, i + offset, s=56, color=color, alpha=.85, zorder=3)
        ax.scatter(60 / median, i, marker='D', s=95, edgecolor='#faf8f3', linewidth=1.3, color=color, zorder=4)
        ax.annotate(f'{60 / median:.2f} min  ·  {median:.1f}×', (60 / median, i), xytext=(12, 16),
                    textcoords='offset points', color=color, fontsize=11, weight='bold')
    ax.set_yticks(range(2), models, fontsize=12)
    ax.set_ylim(1.48, -.48)
    ax.set_xlim(0, max(7, max(60 / r['audio_hours_per_wall_hour'] for r in data['runs']) * 1.28))
    ax.set_xlabel('Projected processing minutes for one hour of audio', fontsize=11, labelpad=10)
    ax.grid(axis='x', color='#d7d4ca', linewidth=.8)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(length=0, pad=8, colors='#263b3b')
    fig.text(.10, .93, 'One hour of audio, on a MacBook Air M4', weight='bold', fontsize=17, color='#203838')
    fig.text(.10, .875, 'Four timed runs per model · dots show individual projections · diamonds use median throughput',
             fontsize=10, color='#486266')
    fig.text(.10, .065, 'Whisper.cpp 1.9.6 · 32 GB RAM · Metal · 4 threads · 2 English LibriVox recordings · 22 Dec 2026',
             fontsize=9, color='#486266')
    fig.subplots_adjust(left=.16, right=.95, top=.80, bottom=.22)
    for ext in ['png', 'svg']:
        fig.savefig(args.output.with_suffix('.' + ext), dpi=180, facecolor=fig.get_facecolor())
    svg = args.output.with_suffix('.svg')
    svg.write_text('\n'.join(line.rstrip() for line in svg.read_text().splitlines()) + '\n')


if __name__ == '__main__':
    main()
