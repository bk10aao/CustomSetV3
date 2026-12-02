import os
import zipfile
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import matplotlib.ticker as mticker
import pandas as pd

v1_path = 'custom-set-v1-results_done.csv' if os.path.exists('custom-set-v1-results_done.csv') else 'custom-set-v1-results.csv'
v3_path = 'custom-set-v3-results_done.csv' if os.path.exists('custom-set-v3-results_done.csv') else 'custom-set-v3-results.csv'

v1 = pd.read_csv(v1_path)
v3 = pd.read_csv(v3_path)

v1['op'] = v1['Benchmark'].str.split('.').str[-1]
v3['op'] = v3['Benchmark'].str.split('.').str[-1]

df = pd.merge(
    v3[['op', 'Param: size', 'Score', 'Score Error (99.9%)']],
    v1[['op', 'Param: size', 'Score', 'Score Error (99.9%)']],
    on=['op', 'Param: size'],
    suffixes=('_v3', '_v1'),
)

COLORS = {
    'V3': '#FF5C5c',  # Neon Coral / Red for V3
    'V1': '#16DB65',  # Bold vibrant green for V1
    'grid': '#252525',
}

FIGURE_SIZE = (12, 6.5)
DPI = 300

op_meta = {
    'benchmarkConstructor': ('new Set()', 'constructor'),
    'benchmarkConstructorCapacity': ('new Set(capacity)', 'constructorCapacity'),
    'benchmarkConstructorCapacityLoadFactor': (
        'new Set(capacity, loadFactor)',
        'constructorCapacityLoadFactor',
    ),
    'benchmarkConstructorCollection': (
        'new Set(collection)',
        'constructorCollection',
    ),
    'benchmarkAdd': ('add(E)', 'add'),
    'benchmarkAddAll': ('addAll(collection)', 'addAll'),
    'benchmarkClear': ('clear()', 'clear'),
    'benchmarkClone': ('clone()', 'clone'),
    'benchmarkContainsHit': ('contains(hit)', 'containsHit'),
    'benchmarkContainsMiss': ('contains(miss)', 'containsMiss'),
    'benchmarkContainsNull': ('contains(null)', 'containsNull'),
    'benchmarkContainsTreeBin': ('contains(treeBin)', 'containsTreeBin'),
    'benchmarkContainsAll': ('containsAll(collection)', 'containsAll'),
    'benchmarkDeserialize': ('deserialize()', 'deserialize'),
    'benchmarkEquals': ('equals(other)', 'equals'),
    'benchmarkHashCode': ('hashCode()', 'hashCode'),
    'benchmarkIsEmpty': ('isEmpty()', 'isEmpty'),
    'benchmarkIteratorRemoveAll': ('iter.remove()', 'iterRemove'),
    'benchmarkIterator': ('iterator()', 'iterator'),
    'benchmarkRemoveHit': ('remove(hit)', 'removeHit'),
    'benchmarkRemoveMiss': ('remove(miss)', 'removeMiss'),
    'benchmarkRemoveAndReadd': ('remove + add(key)', 'removeAndReadd'),
    'benchmarkRemoveAndReaddNull': ('remove + add(null)', 'removeAndReaddNull'),
    'benchmarkRemoveAndReaddTreeBin': (
        'remove + add(treeBin)',
        'removeAndReaddTreeBin',
    ),
    'benchmarkRemoveAllEqualSizeList': (
        'removeAll(equalList)',
        'removeAllEqualList',
    ),
    'benchmarkRemoveAllLargerSet': (
        'removeAll(largerSet)',
        'removeAllLargerSet',
    ),
    'benchmarkRemoveAllSmallList': (
        'removeAll(smallList)',
        'removeAllSmallList',
    ),
    'benchmarkRemoveIf': ('removeIf(predicate)', 'removeIf'),
    'benchmarkRetainAllJdkHashSetArg': (
        'retainAll(HashSet)',
        'retainAllHashSet',
    ),
    'benchmarkRetainAllList': ('retainAll(list)', 'retainAllList'),
    'benchmarkRetainAllOwnSetArg': ('retainAll(ownSet)', 'retainAllOwnSet'),
    'benchmarkRetainAllTreeSetArg': ('retainAll(TreeSet)', 'retainAllTreeSet'),
    'benchmarkSerialize': ('serialize()', 'serialize'),
    'benchmarkSize': ('size()', 'size'),
    'benchmarkSpliterator': ('spliterator()', 'spliterator'),
    'benchmarkToArray': ('toArray()', 'toArray'),
    'benchmarkToArrayT': ('toArray(T[])', 'toArrayT'),
    'benchmarkToString': ('toString()', 'toString'),
}


def format_y_axis(value, pos):
    if value == 0:
        return '0'
    elif value < 10:
        return f'{value:.1f}'
    return f'{int(value):,}'


output_dir = 'V3_V1'
os.makedirs(output_dir, exist_ok=True)

canonical_sizes = sorted(df['Param: size'].unique())
x_positions = list(range(len(canonical_sizes)))

common_ops = set(v1['op']).intersection(set(v3['op']))
ctors = sorted(
    [(k, v[0], v[1]) for k, v in op_meta.items() if k in common_ops and v[1].startswith('constructor')],
    key=lambda x: x[1].lower(),
)
methods = sorted(
    [
        (k, v[0], v[1])
        for k, v in op_meta.items()
        if k in common_ops and not v[1].startswith('constructor')
    ],
    key=lambda x: x[1].lower(),
)
ordered_ops = ctors + methods

generated_files = []
for op_key, title_label, fname in ordered_ops:
    sub = df[df['op'] == op_key].set_index('Param: size').reindex(canonical_sizes)
    v3_vals = sub['Score_v3'].values
    v1_vals = sub['Score_v1'].values

    fig, ax = plt.subplots(figsize=FIGURE_SIZE, dpi=DPI)
    fig.patch.set_alpha(0)
    ax.set_facecolor('none')

    for label, vals, series_key in [
        ('V3', v3_vals, 'V3'),
        ('V1', v1_vals, 'V1'),
    ]:
        color = COLORS[series_key]
        ax.plot(x_positions, vals, color=color, linewidth=1.8, zorder=2)
        ax.scatter(
            x_positions,
            vals,
            color=color,
            s=40,
            marker='o',
            edgecolors=color,
            linewidths=1.5,
            zorder=3,
        )

    legend_elements = [
        Line2D(
            [0],
            [0],
            marker='o',
            color='none',
            markerfacecolor=COLORS['V3'],
            markeredgecolor=COLORS['V3'],
            markeredgewidth=1.5,
            markersize=8,
            label='V3',
            linestyle='none',
        ),
        Line2D(
            [0],
            [0],
            marker='o',
            color='none',
            markerfacecolor=COLORS['V1'],
            markeredgecolor=COLORS['V1'],
            markeredgewidth=1.5,
            markersize=8,
            label='V1',
            linestyle='none',
        ),
    ]

    ax.grid(True, color=COLORS['grid'], linewidth=0.8, linestyle='-', zorder=0)
    ax.set_axisbelow(True)

    ax.set_xticks(x_positions)
    ax.set_xticklabels(
        [f'{s // 1000}K' for s in canonical_sizes],
        color='white',
        fontsize=10,
        rotation=25,
        ha='right',
    )
    ax.tick_params(axis='x', colors='white', length=0, pad=8)
    ax.set_xlim(-0.4, len(canonical_sizes) - 0.6)

    ax.yaxis.set_major_formatter(mticker.FuncFormatter(format_y_axis))
    ax.tick_params(axis='y', colors='white', length=0, pad=8)
    for tick_label in ax.get_yticklabels():
        tick_label.set_color('white')
        tick_label.set_fontsize(10)

    for spine in ax.spines.values():
        spine.set_visible(False)

    ax.set_xlabel('Size', color='white', fontsize=12, labelpad=12)
    ax.set_ylabel('Time (ns)', color='white', fontsize=11, labelpad=10)
    ax.set_title(
        title_label, color='white', fontsize=15, fontweight='bold', pad=14
    )

    leg = ax.legend(
        handles=legend_elements,
        loc='upper center',
        bbox_to_anchor=(0.5, -0.28),
        ncol=2,
        frameon=False,
        fontsize=12,
        handlelength=1.5,
        handletextpad=0.6,
        columnspacing=2.5,
    )
    for text in leg.get_texts():
        text.set_color('white')
        text.set_fontsize(12)

    plt.tight_layout(rect=[0, 0.22, 1, 1])
    out_path = os.path.join(output_dir, f'{fname}.png')
    fig.savefig(
        out_path,
        dpi=DPI,
        transparent=True,
        bbox_inches='tight',
        facecolor='none',
        edgecolor='none',
    )
    plt.close(fig)
    generated_files.append(out_path)

zip_path = 'V3_V1_charts.zip'
with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
    for p in generated_files:
        zf.write(p, arcname=os.path.basename(p))

print(f'Generated {len(generated_files)} V3 vs V1 charts in {output_dir}/ and archived to {zip_path}')