import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np
import pandas as pd
import seaborn as sns

hs = pd.read_csv('hashset-results.csv')
cs = pd.read_csv('custom-set-v3-results.csv')

hs['op'] = hs['Benchmark'].str.split('.').str[-1]
cs['op'] = cs['Benchmark'].str.split('.').str[-1]

df = pd.merge(
    cs[['op', 'Param: size', 'Score', 'Score Error (99.9%)']],
    hs[['op', 'Param: size', 'Score', 'Score Error (99.9%)']],
    on=['op', 'Param: size'],
    suffixes=('_v3', '_jdk')
)
df['speedup'] = df['Score_jdk'] / df['Score_v3']

def overlaps_ci(r):
    v3_lo, v3_hi = r['Score_v3'] - r['Score Error (99.9%)_v3'], r['Score_v3'] + r['Score Error (99.9%)_v3']
    jd_lo, jd_hi = r['Score_jdk'] - r['Score Error (99.9%)_jdk'], r['Score_jdk'] + r['Score Error (99.9%)_jdk']
    return not (v3_hi < jd_lo or jd_hi < v3_lo)

df['ci_overlap'] = df.apply(overlaps_ci, axis=1)

ordered_ops = [
    ('benchmarkConstructor', 'new Set()'),
    ('benchmarkConstructorCapacity', 'new Set(cap)'),
    ('benchmarkConstructorCapacityLoadFactor', 'new Set(cap, lf)'),
    ('benchmarkConstructorCollection', 'new Set(col)'),
    ('benchmarkAdd', 'add(E)'),
    ('benchmarkAddAll', 'addAll(col)'),
    ('benchmarkClear', 'clear()'),
    ('benchmarkClone', 'clone()'),
    ('benchmarkContainsHit', 'contains(hit)'),
    ('benchmarkContainsMiss', 'contains(miss)'),
    ('benchmarkContainsNull', 'contains(null)'),
    ('benchmarkContainsTreeBin', 'contains(treeBin)'),
    ('benchmarkContainsAll', 'containsAll(col)'),
    ('benchmarkDeserialize', 'deserialize()'),
    ('benchmarkEquals', 'equals(other)'),
    ('benchmarkHashCode', 'hashCode()'),
    ('benchmarkIsEmpty', 'isEmpty()'),
    ('benchmarkIterator', 'iterator()'),
    ('benchmarkIteratorRemoveAll', 'iter.remove()'),
    ('benchmarkRemoveAndReadd', 'remove + add(key)'),
    ('benchmarkRemoveAndReaddNull', 'remove + add(null)'),
    ('benchmarkRemoveAndReaddTreeBin', 'remove + add(treeBin)'),
    ('benchmarkRemoveAllEqualSizeList', 'removeAll(equalList)'),
    ('benchmarkRemoveAllLargerSet', 'removeAll(largerSet)'),
    ('benchmarkRemoveAllSmallList', 'removeAll(smallList)'),
    ('benchmarkRemoveIf', 'removeIf(pred)'),
    ('benchmarkRetainAllJdkHashSetArg', 'retainAll(HashSet)'),
    ('benchmarkRetainAllList', 'retainAll(list)'),
    ('benchmarkRetainAllOwnSetArg', 'retainAll(ownSet)'),
    ('benchmarkRetainAllTreeSetArg', 'retainAll(TreeSet)'),
    ('benchmarkSerialize', 'serialize()'),
    ('benchmarkSize', 'size()'),
    ('benchmarkSpliterator', 'spliterator()'),
    ('benchmarkToArray', 'toArray()'),
    ('benchmarkToArrayT', 'toArray(T[])'),
    ('benchmarkToString', 'toString()'),
]

sizes = sorted(df['Param: size'].unique())
size_labels = [f"{s // 1000}K" for s in sizes]

# Asymmetric diverging colormap: -0.5 to +2.0 log2(speedup) centered at 0.0 (1.00x)
# Values > +2.0 log2 (e.g., 445x-8787x) clamp to deep navy/cobalt and get a distinct border/accent
base_cmap = sns.diverging_palette(10, 240, as_cmap=True)
vmin, vcenter, vmax = -0.5, 0.0, 2.0
norm = mcolors.TwoSlopeNorm(vmin=vmin, vcenter=vcenter, vmax=vmax)

vals = []
annots = []
labels = []
extreme_mask = []

for op_key, label in ordered_ops:
    labels.append(label)
    sub = df[df['op'] == op_key].set_index('Param: size').reindex(sizes)
    r_vals, r_ann, r_ext = [], [], []
    for s in sizes:
        sp = float(sub.loc[s, 'speedup'])
        ov = bool(sub.loc[s, 'ci_overlap'])
        is_approx = ov or (0.95 <= sp <= 1.05)
        mark = "≈" if is_approx else ""
        l2 = float(np.log2(max(sp, 1e-9)))
        is_ext = sp >= 100.0
        r_ext.append(is_ext)
        # Plot clipped log2 for color mapping so 0.79x..3.99x span full palette
        r_vals.append(np.clip(l2, vmin, vmax))
        if is_ext:
            r_ann.append(f"{sp:,.0f}x{mark}")
        else:
            r_ann.append(f"{sp:.2f}x{mark}")
    vals.append(r_vals)
    annots.append(r_ann)
    extreme_mask.append(r_ext)

df_vals = pd.DataFrame(vals, index=labels, columns=size_labels)
df_ann = pd.DataFrame(annots, index=labels, columns=size_labels)

fig, ax = plt.subplots(figsize=(16.5, 15.5), facecolor='none')
ax.set_facecolor('none')

sns.heatmap(
    df_vals,
    annot=df_ann.values,
    fmt='',
    cmap=base_cmap,
    norm=norm,
    ax=ax,
    cbar_kws={
        'label': 'log2 Speedup (0.71x to 4.00x range; >=100x outliers clamped & highlighted)',
        'shrink': 0.85,
        'pad': 0.02,
    },
    linewidths=0.7,
    linecolor='#555555',
    annot_kws={'size': 8.5, 'weight': 'bold'},
)

# Highlight extreme outlier cells (>=100x) with a gold border and white text for high contrast
for r_idx in range(len(labels)):
    for c_idx in range(len(size_labels)):
        if extreme_mask[r_idx][c_idx]:
            rect = plt.Rectangle((c_idx, r_idx), 1, 1, fill=False, edgecolor='#ffd166', linewidth=2.2, zorder=4)
            ax.add_patch(rect)
            txt = ax.texts[r_idx * len(size_labels) + c_idx]
            txt.set_color('#ffffff')
            txt.set_zorder(5)

ax.set_title(
    'CustomSetV3 vs. JDK HashSet Speedup Matrix (10K-100K)',
    color='#ffffff',
    fontsize=16,
    fontweight='bold',
    pad=20,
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
    0.5,
    0.012,
    'Speedup = JDK Score / CustomSetV3 Score (ns/op). Color scale spans [-0.5, +2.0] log2 (~0.71x-4.00x); gold-bordered cells (>=100x) are clamped at top of scale.',
    ha='center',
    va='bottom',
    color='#ffffff',
    fontsize=9.5,
    fontstyle='italic',
)

plt.tight_layout(rect=[0, 0.032, 1, 1])
out_path = 'heatmap_v3_vs_jdk_calibrated.png'
plt.savefig(out_path, dpi=300, transparent=True)
plt.close()
print("Saved calibrated heatmap:", out_path)