import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.colors import LinearSegmentedColormap
import matplotlib.cm as cm

# Sharper, unmistakable congestion colors: Pure Green -> Pure Yellow -> Pure Red
CONGESTION_CMAP = LinearSegmentedColormap.from_list(
    'congestion', ['#00FF00', '#FFFF00', '#FF0000'], N=256
)

def congestion_color(occupancy):
    return CONGESTION_CMAP(min(float(occupancy), 1.0))

class Visualizer:
    def __init__(self, network, snapshots, stats, dest_colors):
        self.network   = network
        self.snapshots = snapshots
        self.stats     = stats
        self.dest_colors = dest_colors

    # ------------------------------------------------------------------ helpers
    def _draw_static_base(self, ax):
        ax.set_facecolor('#1a1a24') # Darker, smoother background
        for junc in self.network.junctions.values():
            if junc.junction_id in self.network.sinks:
                c, ec = '#FF1493', 'white' # Deep Pink
                # Dynamically fetch the sink name (e.g., K3_K4) instead of the integer ID
                name = self.network.sinks[junc.junction_id].sink_id
                label = f'{name}\n(sink)'
            elif junc.junction_id in self.network.sources:
                c, ec = '#00FA9A', 'white' # Spring Green
                # Dynamically fetch the source name (e.g., S1_S4) instead of the integer ID
                name = self.network.sources[junc.junction_id].source_id
                label = f'{name}\n(src)'
            else:
                c, ec = '#1E90FF', 'white' # Dodger Blue
                label = f'J{junc.junction_id}'
                
            circle = plt.Circle((junc.x, junc.y), 0.30, color=c, ec=ec, lw=1.5, zorder=8)
            ax.add_patch(circle)
            ax.text(junc.x, junc.y, label, color='white', ha='center', va='center',
                    fontsize=6, fontweight='bold', zorder=9, linespacing=1.1)

    # ------------------------------------------------------------------ animate
    def animate(self, output_path='output/simulation.gif', fps=10, step=2):
        fig, ax = plt.subplots(figsize=(11, 8))
        fig.patch.set_facecolor('#1a1a24')

        all_x = [j.x for j in self.network.junctions.values()]
        all_y = [j.y for j in self.network.junctions.values()]
        pad = 1.3
        ax.set_xlim(min(all_x)-pad, max(all_x)+pad)
        ax.set_ylim(min(all_y)-pad, max(all_y)+pad)
        ax.set_aspect('equal')
        ax.set_title('Traffic Network Simulation', color='#ffffff', fontsize=14, pad=10, fontweight='bold')
        for spine in ax.spines.values():
            spine.set_edgecolor('#444455')
        ax.tick_params(colors='#c9d1d9')

        self._draw_static_base(ax)

        road_collection = {'arrows': [], 'labels': []}
        
        moving_scatter = ax.scatter([], [], s=60, marker='o', zorder=10,
                                     edgecolors='white', linewidths=0.8, alpha=0.9)
        queued_scatter = ax.scatter([], [], s=60, marker='s', zorder=11,
                                     edgecolors='#1a1a24', linewidths=1.2)

        time_txt = ax.text(0.02, 0.97, '', transform=ax.transAxes, color='#ffffff',
                           fontsize=10, va='top', fontweight='bold',
                           bbox=dict(boxstyle='round,pad=0.4', fc='#2a2a35', ec='#444455', alpha=0.9))
        stats_txt = ax.text(0.02, 0.88, '', transform=ax.transAxes, color='#e0e0e0',
                            fontsize=8, va='top',
                            bbox=dict(boxstyle='round,pad=0.4', fc='#2a2a35', ec='#444455', alpha=0.9))

        sm = cm.ScalarMappable(cmap=CONGESTION_CMAP, norm=plt.Normalize(0, 1))
        sm.set_array([])
        cbar = fig.colorbar(sm, ax=ax, fraction=0.025, pad=0.02, aspect=20)
        cbar.set_label('Road Congestion', color='#ffffff', fontsize=9, fontweight='bold')
        cbar.ax.tick_params(colors='#ffffff', labelsize=8)
        cbar.set_ticks([0, 0.33, 0.66, 1.0])
        cbar.set_ticklabels(['Free', 'Mild', 'Heavy', 'Full'])

        # Fetch actual string names for the legend instead of raw integer IDs
        dest_patches = [mpatches.Patch(color=c, label=f'Dest: {self.network.sinks[d].sink_id}')
                        for d, c in self.dest_colors.items()]
        type_patches = [
            plt.Line2D([0], [0], marker='o', color='w', markerfacecolor='#ffffff', markeredgecolor='black', markersize=8, label='Moving'),
            plt.Line2D([0], [0], marker='s', color='w', markerfacecolor='#ffffff', markeredgecolor='black', markersize=8, label='Queued'),
            plt.Line2D([0], [0], marker='o', color='w', markerfacecolor='#00FA9A', markersize=8, label='Source Junc'),
            plt.Line2D([0], [0], marker='o', color='w', markerfacecolor='#FF1493', markersize=8, label='Sink Junc'),
        ]
        ax.legend(handles=dest_patches + type_patches,
                  loc='lower right', facecolor='#2a2a35',
                  labelcolor='#ffffff', fontsize=8, edgecolor='#444455', framealpha=0.95, ncol=2)

        frames = self.snapshots[::step]

        def update(fd):
            for a in road_collection['arrows']:
                a.remove()
            for a in road_collection['labels']:
                a.remove()
            road_collection['arrows'].clear()
            road_collection['labels'].clear()

            road_states = fd.get('road_states', {})
            for road in self.network.roads.values():
                fj = self.network.junctions[road.from_junction]
                tj = self.network.junctions[road.to_junction]
                rs  = road_states.get(road.road_id, {})
                occ = rs.get('occupancy', 0.0)
                qlen = rs.get('queue_len', 0)
                color = congestion_color(occ)

                dx, dy = tj.x - fj.x, tj.y - fj.y
                dist = max((dx**2 + dy**2)**0.5, 0.001)
                shrink = 0.32 / dist
                arr = ax.annotate('', xy=(tj.x - shrink*dx, tj.y - shrink*dy),
                            xytext=(fj.x + shrink*dx, fj.y + shrink*dy),
                            arrowprops=dict(arrowstyle='->', color=color, lw=2.5,
                                            connectionstyle='arc3,rad=0.05',
                                            mutation_scale=12), zorder=4)
                road_collection['arrows'].append(arr)

                mx, my = (fj.x+tj.x)/2, (fj.y+tj.y)/2
                px, py = -dy/dist, dx/dist
                txt = f'{road.road_id}' + (f' Q:{qlen}' if qlen > 0 else '')
                lbl = ax.text(mx + 0.2*px, my + 0.2*py, txt,
                              color='#ffffff' if qlen > 0 else '#8b949e',
                              fontsize=6, ha='center', va='center', zorder=6, fontweight='bold' if qlen > 0 else 'normal',
                              path_effects=[pe.withStroke(linewidth=2, foreground='#1a1a24')])
                road_collection['labels'].append(lbl)

            mv = [v for v in fd['vehicles'] if not v['queued']]
            qv = [v for v in fd['vehicles'] if v['queued']]

            moving_scatter.set_offsets([[v['x'], v['y']] for v in mv] or np.empty((0,2)))
            moving_scatter.set_color([v['color'] for v in mv] or [])

            # Longitudinal Queue Stacking Logic
            queue_offsets = {}
            for v in qv:
                road = self.network.roads[v['current_road']] if 'current_road' in v else None
                if not road: continue
                fj = self.network.junctions[road.from_junction]
                tj = self.network.junctions[road.to_junction]
                
                rid = road.road_id
                if rid not in queue_offsets:
                    queue_offsets[rid] = 0
                offset_idx = queue_offsets[rid]
                queue_offsets[rid] += 1
                
                dx, dy = tj.x - fj.x, tj.y - fj.y
                dist = max((dx**2 + dy**2)**0.5, 0.001)
                
                progress_pos = 0.90 - (offset_idx * 0.06)
                progress_pos = max(0.1, progress_pos) 
                
                px, py = -dy / dist, dx / dist
                lateral = (offset_idx // 15) * 0.15 

                v['x'] = fj.x + progress_pos * dx + lateral * px
                v['y'] = fj.y + progress_pos * dy + lateral * py

            queued_scatter.set_offsets([[v['x'], v['y']] for v in qv] or np.empty((0,2)))
            queued_scatter.set_color([v['color'] for v in qv] or [])

            total_q = sum(rs.get('queue_len', 0) for rs in road_states.values())
            worst = max(road_states.items(),
                        key=lambda x: x[1].get('occupancy', 0), default=(None, {}))
            time_txt.set_text(f'Time: {fd["time"]:.0f}')
            stats_txt.set_text(
                f'Moving : {len(mv)}\n'
                f'Queued : {len(qv)}\n'
                f'Worst  : {worst[0]} ({worst[1].get("occupancy",0)*100:.0f}%)'
            )
            return moving_scatter, queued_scatter, time_txt, stats_txt

        anim = FuncAnimation(fig, update, frames=frames, interval=100, blit=False)
        anim.save(output_path, writer=PillowWriter(fps=fps))
        plt.close()
        print(f"Animation → {output_path}")

    # ------------------------------------------------------------------ stats dashboard
    def plot_statistics(self, metrics_results, output_path='output/stats.png'):
        r = metrics_results
        
        # INCREASED FIGSIZE to cleanly fit 5 vertical rows
        fig = plt.figure(figsize=(16, 26))
        fig.suptitle('Traffic Simulation — Performance Metrics Dashboard',
                    fontsize=20, fontweight='bold', y=0.97, color='#111')
        fig.patch.set_facecolor('#E8ECEF') 

        # 5 ROWS, 1 COLUMN LAYOUT (stacked vertically)
        gs = fig.add_gridspec(5, 1,
                            height_ratios=[1, 1, 1.2, 1.2, 1.2],
                            hspace=0.5)

        ax_net   = fig.add_subplot(gs[0, 0])
        ax_veh   = fig.add_subplot(gs[1, 0])
        ax_occ   = fig.add_subplot(gs[2, 0])
        ax_junc  = fig.add_subplot(gs[3, 0])
        ax_road2 = fig.add_subplot(gs[4, 0])

        # New distinct palette for the charts
        PALETTE = ['#1E90FF', '#FF8C00', '#FF1493', '#00FA9A', '#8A2BE2', '#00FFFF', '#FF4500']

        # ── Panel 1: Network summary table ─
        ax_net.axis('off')
        ax_net.set_title('Network-Level Metrics', fontweight='bold', fontsize=14)
        nv = r['network']
        rows = [
            ['Throughput',         f"{nv['throughput'][0]:.3f}",        'vehicles/step'],
            ['Network Efficiency', f"{nv['network_efficiency'][0]:.3f}", '0–1 (1=no delay)'],
            ['─────────────',      '──────────',                         '──────────'],
            ['Total Spawned',  str(self.stats['total_spawned']),  'vehicles'],
            ['Total Arrived',  str(self.stats['total_arrived']),  'vehicles'],
            ['Avg Travel Time',
            f"{np.mean(self.stats['travel_times']):.2f}" if self.stats['travel_times'] else 'N/A', 'steps'],
            ['Peak Active',    str(max(self.stats['active_counts'])), 'vehicles'],
        ]
        table = ax_net.table(cellText=rows,
                            colLabels=['Metric', 'Value', 'Unit'],
                            cellLoc='center', loc='center',
                            colWidths=[0.35, 0.20, 0.20])
        table.auto_set_font_size(False)
        table.set_fontsize(12)
        table.scale(1, 2.0)
        for (row, col), cell in table.get_celld().items():
            if row == 0:
                cell.set_facecolor('#2c3e50')
                cell.set_text_props(color='white', fontweight='bold')
            elif rows[row-1][0].startswith('─'):
                cell.set_facecolor('#dce0e5')
                cell.set_text_props(color='#555')
            else:
                cell.set_facecolor('#f4f6f9' if row % 2 == 0 else 'white')

        # ── Panel 2: Vehicle-Level ────────────────────────────────
        ax_veh.set_facecolor('#FFFFFF')
        vkeys   = list(r['vehicle'].keys())
        vvals   = [r['vehicle'][k][0] for k in vkeys]
        vlabels = ['Travel\nDelay', 'Avg\nWait Time', 'Avg\nStops']
        bars = ax_veh.bar(vlabels, vvals, color=PALETTE[:3],
                        edgecolor='black', width=0.3, zorder=3)
        for bar, val in zip(bars, vvals):
            ax_veh.text(bar.get_x() + bar.get_width()/2,
                        bar.get_height() + 0.05,
                        f'{val:.2f}', ha='center', fontsize=12, fontweight='bold')
        ax_veh.set_title('Vehicle-Level Metrics', fontweight='bold', fontsize=14)
        ax_veh.set_ylabel('Steps / Count', fontsize=11)
        ax_veh.grid(axis='y', alpha=0.3, color='gray', zorder=0)
        ax_veh.set_axisbelow(True)

        # ── Panel 3: Road Occupancy ───────
        ax_occ.set_facecolor('#FFFFFF')
        road_ids  = sorted(r['road'].keys(), key=str)
        mean_occs = [r['road'][rid]['mean_occupancy'] * 100 for rid in road_ids]
        colors    = [('#FF0000' if o >= 66 else '#FFFF00' if o >= 40
                    else '#00FF00') for o in mean_occs]
        x = range(len(road_ids))
        bars_occ = ax_occ.bar(x, mean_occs, color=colors,
                            edgecolor='black', width=0.6, zorder=3)
        for bar, val in zip(bars_occ, mean_occs):
            if val > 1:
                ax_occ.text(bar.get_x() + bar.get_width()/2,
                            bar.get_height() + 0.5,
                            f'{val:.0f}%', ha='center', fontsize=9,
                            fontweight='bold', rotation=90 if len(road_ids) > 20 else 0)
        ax_occ.axhline(66, color='#FF0000', lw=1.5, ls='--',
                    alpha=0.8, label='Congestion threshold (66%)')
        ax_occ.axhline(40, color='#FF8C00', lw=1.5,   ls=':',
                    alpha=0.8, label='Warning threshold (40%)')
        ax_occ.set_xticks(list(x))
        ax_occ.set_xticklabels([str(r_) for r_ in road_ids],
                                fontsize=10, rotation=45, ha='right')
        ax_occ.set_title('Road / Segment-Level — Mean Occupancy (all roads)', fontweight='bold', fontsize=14)
        ax_occ.set_ylabel('Mean Occupancy %', fontweight='bold', fontsize=11)
        ax_occ.set_ylim(0, max(mean_occs) * 1.25 + 5)
        ax_occ.legend(fontsize=10, loc='upper right')
        ax_occ.grid(axis='y', alpha=0.3, color='gray', zorder=0)
        ax_occ.set_axisbelow(True)

        # ── Panel 4: Junction metrics ──────────────────────────────
        ax_junc.set_facecolor('#FFFFFF')
        jids    = sorted(r['junction'].keys(), key=str)
        j_delay = [r['junction'][j]['avg_delay_per_vehicle'] for j in jids]
        j_maxq  = [r['junction'][j]['max_queue_length']      for j in jids]
        j_util  = [r['junction'][j]['utilisation_pct']       for j in jids]
        xj = np.arange(len(jids))
        w2 = 0.26
        ax_junc.bar(xj - w2, j_delay, width=w2, label='Avg Delay',
                    color='#1E90FF', edgecolor='black', zorder=3)
        ax_junc.bar(xj,      j_maxq,  width=w2, label='Max Queue',
                    color='#FF0000', edgecolor='black', zorder=3)
        axjb = ax_junc.twinx()
        axjb.bar(xj + w2, j_util, width=w2, label='Utilisation %',
                color='#00FA9A', edgecolor='black', alpha=0.9, zorder=3)
        ax_junc.set_xticks(xj)
        
        # Replace integer IDs on the X-axis with actual names (e.g., S1_S4 instead of 6)
        def get_j_label(jid):
            if jid in self.network.sinks: return self.network.sinks[jid].sink_id
            if jid in self.network.sources: return self.network.sources[jid].source_id
            return f'J{jid}'
            
        ax_junc.set_xticklabels([get_j_label(j) for j in jids], fontsize=10)
        ax_junc.set_title('Junction-Level Metrics', fontweight='bold', fontsize=14)
        ax_junc.set_ylabel('Delay / Queue', color='#333', fontweight='bold', fontsize=11)
        axjb.set_ylabel('Utilisation %', color='#009955', fontweight='bold', fontsize=11)
        axjb.tick_params(axis='y', colors='#009955')
        l1, lb1 = ax_junc.get_legend_handles_labels()
        l2, lb2 = axjb.get_legend_handles_labels()
        ax_junc.legend(l1 + l2, lb1 + lb2, fontsize=10, loc='upper left')
        ax_junc.grid(axis='y', alpha=0.3, color='gray', zorder=0)
        ax_junc.set_axisbelow(True)

        # ── Panel 5: Road Queue length + Congestion steps ─────────
        ax_road2.set_facecolor('#FFFFFF')
        mean_qlens = [r['road'][rid]['mean_queue_len']     for rid in road_ids]
        cong_steps = [r['road'][rid]['time_in_congestion'] for rid in road_ids]
        xr = np.arange(len(road_ids))
        w  = 0.38
        ax_road2.bar(xr - w/2, mean_qlens, width=w, label='Avg Queue Len',
                    color='#FF8C00', edgecolor='black', zorder=3)
        ax2b = ax_road2.twinx()
        ax2b.bar(xr + w/2, cong_steps, width=w, label='Congestion Steps',
                color='#FF1493', edgecolor='black', alpha=0.8, zorder=3)
        ax_road2.set_xticks(xr)
        ax_road2.set_xticklabels([str(r_) for r_ in road_ids],
                                fontsize=10, rotation=45, ha='right')
        ax_road2.set_title('Road Queue Length & Congestion Steps', fontweight='bold', fontsize=14)
        ax_road2.set_ylabel('Avg Queue Len', color='#cc7000', fontweight='bold', fontsize=11)
        ax2b.set_ylabel('Congestion Steps', color='#c71072', fontweight='bold', fontsize=11)
        ax2b.tick_params(axis='y', colors='#c71072')
        lines1, labels1 = ax_road2.get_legend_handles_labels()
        lines2, labels2 = ax2b.get_legend_handles_labels()
        ax_road2.legend(lines1 + lines2, labels1 + labels2, fontsize=10, loc='upper right')
        ax_road2.grid(axis='y', alpha=0.3, color='gray', zorder=0)
        ax_road2.set_axisbelow(True)

        plt.savefig(output_path, dpi=130, bbox_inches='tight')
        plt.close()
        print(f"Stats dashboard → {output_path}")