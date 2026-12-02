import matplotlib
matplotlib.use('Agg')
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

HS_CSV = 'hashset-results.csv'
CS_CSV = 'custom-set-v3-results.csv'
OUTPUT_PNG = 'heatmap_v3_vs_jdk_calibrated.png'

# 1. Load and align benchmark results
hs = pd.read_csv(HS_CSV)
cs = pd.read_csv(CS_CSV)

hs['op'] = hs['Benchmark'].str.split('.').str[-1]
cs['op'] = cs['Benchmark'].str.split('.').str[-1]

df = pd.merge(
    cs[['op', 'Param: size', 'Score', 'Score Error (99.9%)']],
    hs[['op', 'Param: size', 'Score', 'Score Error (99.9%)']],
    on=['op', 'Param: size'],
    suffixes=('_cs', '_hs'),
)

# Speedup > 1.00x means CustomSetV3 is faster (lower ns/op than JDK HashSet)
df['speedup'] = df['Score_hs'] / df['Score_cs']


def overlaps_ci(row: pd.Series) -> bool:
    cs_lo = row['Score_cs'] - row['Score Error (99.9%)_cs']
    cs_hi = row['Score_cs'] + row['Score Error (99.9%)_cs']
    hs_lo = row['Score_hs'] - row['Score Error (99.9%)_hs']
    hs_hi = row['Score_hs'] + row['Score Error (99.9%)_hs']
    return not (cs_hi < hs_lo or hs_hi < cs_lo)


df['ci_overlap'] = df.apply(overlaps_ci, axis=1)

# 2. Operation ordering and display labels
op_meta = {
    'benchmarkConstructor': 'new Set()',
    'benchmarkConstructorCapacity': 'new Set(cap)',
    'benchmarkConstructorCapacityLoadFactor': 'new Set(cap, lf)',
    'benchmarkConstructorCollection': 'new Set(col)',
    'benchmarkAdd': 'add(E)',
    'benchmarkAddAll': 'addAll(col)',
    'benchmarkClear': 'clear()',
    'benchmarkClone': 'clone()',
    'benchmarkContainsHit': 'contains(hit)',
    'benchmarkContainsMiss': 'contains(miss)',
    'benchmarkContainsNull': 'contains(null)',
    'benchmarkContainsTreeBin': 'contains(treeBin)',
    'benchmarkContainsAll': 'containsAll(col)',
    'benchmarkDeserialize': 'deserialize()',
    'benchmarkEquals': 'equals(other)',
    'benchmarkHashCode': 'hashCode()',
    'benchmarkIsEmpty': 'isEmpty()',
    'benchmarkIterator': 'iterator()',
    'benchmarkIteratorRemoveAll': 'iter.remove()',
    'benchmarkRemoveHit': 'remove(hit)',
    'benchmarkRemoveMiss': 'remove(miss)',
    'benchmarkRemoveAndReadd': 'remove + add(key)',
    'benchmarkRemoveAndReaddNull': 'remove + add(null)',
    'benchmarkRemoveAndReaddTreeBin': 'remove + add(treeBin)',
    'benchmarkRemoveAllEqualSizeList': 'removeAll(equalList)',
    'benchmarkRemoveAllLargerSet': 'removeAll(largerSet)',
    'benchmarkRemoveAllSmallList': 'removeAll(smallList)',
    'benchmarkRemoveIf': 'removeIf(pred)',
    'benchmarkRetainAllJdkHashSetArg': 'retainAll(HashSet)',
    'benchmarkRetainAllList': 'retainAll(list)',
    'benchmarkRetainAllOwnSetArg': 'retainAll(ownSet)',
    'benchmarkRetainAllTreeSetArg': 'retainAll(TreeSet)',
    'benchmarkSerialize': 'serialize()',
    'benchmarkSize': 'size()',
    'benchmarkSpliterator': 'spliterator()',
    'benchmarkToArray': 'toArray()',
    'benchmarkToArrayT': 'toArray(T[])',
    'benchmarkToString': 'toString()',
}

ordered_keys = [k for k in op_meta if k in set(df['op'])]
sizes = sorted(df['Param: size'].unique())
size_labels = [f'{s // 1000}K' for s in sizes]

# 3. Calibrated log2 scale (-0.5 to +2.0 ~ 0.71x to 4.00x) to prevent extreme outliers from washing out contrast
cmap = sns.diverging_palette(10, 240, as_cmap=True)
vmin, vcenter, vmax = -0.5, 0.0, 2.0
norm = mcolors.TwoSlopeNorm(vmin=vmin, vcenter=vcenter, vmax=vmax)

vals, annots, row_labels, extreme_mask = [], [], [], []
for op_key in ordered_keys:
    row_labels.append(op_meta[op_key])
    sub = df[df['op'] == op_key].set_index('Param: size').reindex(sizes)
    r_vals, r_ann, r_ext = [], [], []
    for s in sizes:
        sp = float(sub.loc[s, 'speedup'])
        ov = bool(sub.loc[s, 'ci_overlap'])
        is_approx = ov or (0.95 <= sp <= 1.05)
        mark = '≈' if is_approx else ''
        is_ext = sp >= 100.0
        r_ext.append(is_ext)
        r_vals.append(float(np.clip(np.log2(max(sp, 1e-9)), vmin, vmax)))
        r_ann.append(f'{sp:,.0f}x{mark}' if is_ext else f'{sp:.2f}x{mark}')
    vals.append(r_vals)
    annots.append(r_ann)
    extreme_mask.append(r_ext)

df_vals = pd.DataFrame(vals, index=row_labels, columns=size_labels)
df_ann = pd.DataFrame(annots, index=row_labels, columns=size_labels)

# 4. Render transparent dark-theme-ready heatmap
fig, ax = plt.subplots(figsize=(16.5, 15.5), facecolor='none')
ax.set_facecolor('none')

sns.heatmap(
    df_vals,
    annot=df_ann.values,
    fmt='',
    cmap=cmap,
    norm=norm,
    ax=ax,
    cbar_kws={
        'label': 'log2 Speedup ([-0.5, +2.0] ~ 0.71x–4.00x; >=100x clamped & bordered)',
        'shrink': 0.85,
        'pad': 0.02,
    },
    linewidths=0.7,
    linecolor='#555555',
    annot_kws={'size': 8.5, 'weight': 'bold'},
)

# Highlight >=100x outlier cells so their clamped color is unmistakable
for r_idx in range(len(row_labels)):
    for c_idx in range(len(size_labels)):
        if extreme_mask[r_idx][c_idx]:
            rect = plt.Rectangle(
                (c_idx, r_idx), 1, 1,
                fill=False, edgecolor='#ffd166', linewidth=2.2, zorder=4
            )
            ax.add_patch(rect)
            txt = ax.texts[r_idx * len(size_labels) + c_idx]
            txt.set_color('#ffffff')
            txt.set_zorder(5)

ax.set_title(
    'CustomSetV3 vs. JDK HashSet Speedup Matrix (10K–100K)',
    color='#ffffff', fontsize=16, fontweight='bold', pad=20
)
ax.set_ylabel('Benchmark Operation', color='#ffffff', fontsize=12, labelpad=10)
ax.set_xlabel('Collection Size', color='#ffffff', fontsize=12, labelpad=10)
ax.tick_params(colors='#ffffff', labelsize=10)
plt.xticks(rotation=0)
plt.yticks(rotation=0)

cbar = ax.collections[0].colorbar
cbar.ax.tick_params(colors='#ffffff', labelsize=10)
cbar.ax.yaxis.label.set_color('#ffffff')
cbar.ax.yaxis.label.set_size(11)

fig.text(
    0.5, 0.012,
    'Speedup = JDK Score / CustomSetV3 Score (ns/op). "≈" marks 0.95x–1.05x or overlapping 99.9% CIs; gold border marks >=100x outliers.',
    ha='center', va='bottom', color='#ffffff', fontsize=9.5, fontstyle='italic'
)

plt.tight_layout(rect=[0, 0.032, 1, 1])
plt.savefig(OUTPUT_PNG, dpi=300, transparent=True)
plt.close()
print(f'Saved {OUTPUT_PNG}')