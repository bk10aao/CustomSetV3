import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from scipy.stats import gmean

v1_path = 'custom-set-v1-results_done.csv' if os.path.exists('custom-set-v1-results_done.csv') else 'custom-set-v1-results.csv'
v3_path = 'custom-set-v3-results_done.csv' if os.path.exists('custom-set-v3-results_done.csv') else 'custom-set-v3-results.csv'

v1 = pd.read_csv(v1_path)
v3 = pd.read_csv(v3_path)

v1['op'] = v1['Benchmark'].str.split('.').str[-1]
v3['op'] = v3['Benchmark'].str.split('.').str[-1]

df = pd.merge(
    v3[['op', 'Param: size', 'Score']],
    v1[['op', 'Param: size', 'Score']],
    on=['op', 'Param: size'],
    suffixes=('_v3', '_v1')
)

op_labels = {'benchmarkConstructor': 'new Set()', 'benchmarkConstructorCapacity': 'new Set(capacity)', 'benchmarkConstructorCapacityLoadFactor': 'new Set(capacity, lf)', 'benchmarkConstructorCollection': 'new Set(collection)', 'benchmarkAdd': 'add(E)', 'benchmarkAddAll': 'addAll(collection)', 'benchmarkClear': 'clear()', 'benchmarkClone': 'clone()', 'benchmarkContainsHit': 'contains(hit)', 'benchmarkContainsMiss': 'contains(miss)', 'benchmarkContainsNull': 'contains(null)', 'benchmarkContainsTreeBin': 'contains(treeBin)', 'benchmarkContainsAll': 'containsAll(col)', 'benchmarkDeserialize': 'deserialize()', 'benchmarkEquals': 'equals(other)', 'benchmarkHashCode': 'hashCode()', 'benchmarkIsEmpty': 'isEmpty()', 'benchmarkIteratorRemoveAll': 'iter.remove()', 'benchmarkIterator': 'iterator()', 'benchmarkRemoveHit': 'remove(hit)', 'benchmarkRemoveMiss': 'remove(miss)', 'benchmarkRemoveAndReadd': 'remove + add(key)', 'benchmarkRemoveAndReaddNull': 'remove + add(null)', 'benchmarkRemoveAndReaddTreeBin': 'remove + add(treeBin)', 'benchmarkRemoveAllEqualSizeList': 'removeAll(equalList)', 'benchmarkRemoveAllLargerSet': 'removeAll(largerSet)', 'benchmarkRemoveAllSmallList': 'removeAll(smallList)', 'benchmarkRemoveIf': 'removeIf(predicate)', 'benchmarkRetainAllJdkHashSetArg': 'retainAll(HashSet)', 'benchmarkRetainAllList': 'retainAll(list)', 'benchmarkRetainAllOwnSetArg': 'retainAll(ownSet)', 'benchmarkRetainAllTreeSetArg': 'retainAll(TreeSet)', 'benchmarkSerialize': 'serialize()', 'benchmarkSize': 'size()', 'benchmarkSpliterator': 'spliterator()', 'benchmarkToArray': 'toArray()', 'benchmarkToArrayT': 'toArray(T[])', 'benchmarkToString': 'toString()'}

excluded_ops = {'benchmarkConstructorCapacityLoadFactor', 'benchmarkRetainAllList', 'benchmarkConstructorCapacity', 'benchmarkClear'}

v3_win_color = '#FF5C5c'   # Neon Coral / Red for V3
v1_win_color = '#16DB65'   # Bold vibrant green for V1

ratios = []
labels = []
colors = []
omitted_notes = []

common_ops = set(v1['op']).intersection(set(v3['op']))

for op_key, label in op_labels.items():
    if op_key not in common_ops:
        continue
    sub = df[df['op'] == op_key].sort_values('Param: size')
    v3_vals = pd.to_numeric(sub['Score_v3'], errors='coerce').fillna(1).replace(0, 1).values
    v1_vals = pd.to_numeric(sub['Score_v1'], errors='coerce').fillna(1).replace(0, 1).values

    g_v3 = float(gmean(v3_vals))
    g_v1 = float(gmean(v1_vals))

    # Speedup > 1.0x means V3 is faster (lower ns/op than V1)
    if g_v3 < g_v1:
        speedup = g_v1 / g_v3
        signed_val = speedup - 1.0
        faster_ver = 'V3'
        color = v3_win_color
    else:
        speedup = g_v3 / g_v1
        signed_val = -(speedup - 1.0)
        faster_ver = 'V1'
        color = v1_win_color

    if op_key in excluded_ops:
        omitted_notes.append(f"{label}: {speedup:,.1f}x ({faster_ver} faster)")
    else:
        ratios.append(signed_val)
        labels.append(label)
        colors.append(color)

sorted_indices = np.argsort(ratios)
sorted_ratios = [ratios[i] for i in sorted_indices]
sorted_labels = [labels[i] for i in sorted_indices]
sorted_colors = [colors[i] for i in sorted_indices]

min_ratio = min(sorted_ratios)
max_ratio = max(sorted_ratios)
span = max(max_ratio - min_ratio, 0.1)
pad = span * 0.20

left_limit = (min_ratio - pad) if min_ratio < 0 else -pad * 0.25
right_limit = (max_ratio + pad) if max_ratio > 0 else pad * 0.25

fig_height = max(8, len(labels) * 0.36)
fig, ax = plt.subplots(figsize=(12, fig_height), facecolor='none')
ax.set_facecolor('none')

ax.barh(range(len(sorted_labels)), sorted_ratios, color=sorted_colors, alpha=0.9, height=0.62)
ax.axvline(x=0, color='#ffffff', linewidth=1.2)
ax.set_xlim(left_limit, right_limit)

label_offset = (right_limit - left_limit) * 0.012
for idx, val in enumerate(sorted_ratios):
    mult = abs(val) + 1.0
    text_str = '1.00x' if abs(val) < 1e-4 else f'{mult:.2f}x'
    if val >= 0:
        ax.text(val + label_offset, idx, text_str,
                va='center', ha='left', color='#ffffff', fontsize=9, fontweight='bold')
    else:
        ax.text(val - label_offset, idx, text_str,
                va='center', ha='right', color='#ffffff', fontsize=9, fontweight='bold')

def format_multiplier(x, _):
    if abs(x) < 1e-6:
        return 'Tie'
    mult = abs(x) + 1.0
    return f'{mult:.2f}x' if span < 2.0 else f'{mult:.1f}x'

ax.xaxis.set_major_formatter(FuncFormatter(format_multiplier))
ax.tick_params(axis='x', colors='#ffffff', labelsize=10.5, pad=6)

ax.set_ylim(-0.5, len(labels) - 0.5)
ax.set_yticks(range(len(sorted_labels)))
ax.set_yticklabels(sorted_labels, color='#ffffff', fontsize=9.5)

ax.set_title(
    'Overall Relative Performance Comparison (V3 vs V1)\n(Geometric Mean Across All Sizes)',
    fontsize=14, fontweight='bold', pad=15, color='#ffffff'
)

zero_rel_x = (0.0 - left_limit) / (right_limit - left_limit)
ax.text(zero_rel_x - 0.02, -0.065, '← V1 Faster', transform=ax.transAxes,
        ha='right', va='top', color='#ffffff', fontsize=10.5, fontweight='bold')
ax.text(zero_rel_x, -0.065, '|', transform=ax.transAxes,
        ha='center', va='top', color='#ffffff', fontsize=10.5, fontweight='bold')
ax.text(zero_rel_x + 0.02, -0.065, 'V3 Faster →', transform=ax.transAxes,
        ha='left', va='top', color='#ffffff', fontsize=10.5, fontweight='bold')

ax.text(0.5, -0.115, 'Relative Speedup Multiplier (Tie = 1.0x)',
        transform=ax.transAxes, ha='center', va='top', fontsize=11.5, color='#ffffff')

if omitted_notes:
    note_text = "* Omitted extreme outliers to preserve scale readability — " + " | ".join(omitted_notes)
    fig.text(0.5, 0.012, note_text,
             ha='center', va='bottom', color='#ffffff', fontsize=9.5, fontstyle='italic')

ax.grid(True, axis='x', linestyle='--', alpha=0.3, color='#888888')
ax.tick_params(colors='#ffffff', which='both', length=0)

for spine in ax.spines.values():
    spine.set_edgecolor('#555555')

plt.subplots_adjust(left=0.22, right=0.97, top=0.91, bottom=0.15)
plt.savefig('geometric.png', dpi=300, transparent=True, facecolor='none', edgecolor='none')
plt.close()
