"""
5 Sources: S1, S4 (top-left), S2, S5 (mid-left), S3 (mid-right)
5 Sinks:   K2 (top-right), K3, K4 (bot-left), K1, K5 (bot-right)
6 Internal junctions (circles): J0-J5
All roads are bi-directional (one directional road each way).

Layout (x, y):

  S1(-0.5,4.5)  S4(-0.5,3.5)
        ↘       ↗
  S1,S4 ──► J0(3,4) ──► J1(6,4) ──► K2(9.5,4)
                  ▲│           ▲│
  S2,S5 ──► J2(3,2) ──► J3(6,2) ◄── S3(9.5,2)
                  ▲│           ▲│
  K3,K4  ◄─ J4(3,0) ──► J5(6,0) ──► K1,K5

Usage: python3 main.py
"""
import numpy as np
np.random.seed(42)

from traffic_sim import (
    Road, Junction, TrafficSource, Sink,
    Network, SimulationEngine, Visualizer, Statistics
)

# ═══════════════════════════════════════════════════════
#  SIMULATION PARAMETERS
# ═══════════════════════════════════════════════════════
TOTAL_STEPS       = 400     # how long the simulation runs
DT                = 1.0     # time per step (seconds / abstract unit)
VEHICLE_SPEED     = 0.1     # progress per step per unit length
SPAWN_RATE        = 0.4     # avg vehicles spawned per step (Poisson λ)
SPAWN_MODE        = 'poisson'  # 'poisson' or 'constant'

# Congestion-aware routing penalty:
#   effective_cost = road.length * (1 + CONGESTION_FACTOR * road.occupancy)
#   0   → pure shortest path (static, ignores congestion)
#   10  → aggressive avoidance of any congested road
CONGESTION_FACTOR = 5
# ═══════════════════════════════════════════════════════

# Road parameters
H_LEN  = 3.5   # horizontal road length (junction-to-junction)
V_LEN  = 3.5   # vertical road length
H_CAP  = 8     # capacity of horizontal roads
V_CAP  = 8     # capacity of vertical roads

def build_network() -> Network:
    net = Network()
    
    # 1. JUNCTIONS (Merged S1/S4, S2/S5, K3/K4, and K1/K5)
    junction_specs = [
        # Internal junctions
        (0,  '3-way',    3,    4  ),  # J0 top-left internal
        (1,  '3-way',    6,    4  ),  # J1 top-right internal
        (2,  '4-way',    3,    2  ),  # J2 mid-left internal
        (3,  '4-way',    6,    2  ),  # J3 mid-right internal
        (4,  '3-way',    3,    0  ),  # J4 bot-left internal
        (5,  '3-way',    6,    0  ),  # J5 bot-right internal
        
        # Combined Sources
        (6,  'source',  -0.5,  4.0),  # S1 & S4 combined
        (7,  'source',  -0.5,  2.0),  # S2 & S5 combined
        (8,  'source',   9.5,  2.0),  # S3
        
        # Combined Sinks
        (9,  'sink',     9.5,  4.0),  # K2
        (10, 'sink',    -0.5,  0.0),  # K3 & K4 combined
        (11, 'sink',     9.5,  0.0),  # K1 & K5 combined
    ]
    for jid, jtype, x, y in junction_specs:
        net.add_junction(Junction(jid, jtype, x, y))
        
    # 2. ROADS (Reduced to match merged nodes)
    road_specs = [
        # ── Combined Sources → J0 & J2 ───────────────────────────
        ('R00',   6,  0, H_CAP, 3.5),  # S1,S4 → J0
        ('R01',   0,  6, H_CAP, 3.5),  # J0 → S1,S4 (reverse)
        ('R06',   7,  2, H_CAP, 3.5),  # S2,S5 → J2
        ('R07',   2,  7, H_CAP, 3.5),  # J2 → S2,S5 (reverse)

        # ── Source → J3 (S3) ─────────────────────────────────────
        ('R10',   8,  3, H_CAP, 3.5),  # S3  → J3
        ('R11',   3,  8, H_CAP, 3.5),  # J3  → S3   (reverse)

        # ── J1 → Sink K2 ─────────────────────────────────────────
        ('R04',   1,  9, H_CAP, 3.5),  # J1  → K2
        ('R05',   9,  1, H_CAP, 3.5),  # K2  → J1   (reverse)

        # ── J4 & J5 → Combined Sinks ─────────────────────────────
        ('R13',   4, 10, H_CAP, 3.5),  # J4  → K3,K4
        ('R12',  10,  4, H_CAP, 3.5),  # K3,K4 → J4 (reverse)
        ('R16',   5, 11, H_CAP, 3.5),  # J5  → K1,K5
        ('R17',  11,  5, H_CAP, 3.5),  # K1,K5 → J5 (reverse)

        # ── Internal: Horizontal ─────────────────────────────────
        ('R02',   0,  1, H_CAP, H_LEN),  # J0 → J1
        ('R03',   1,  0, H_CAP, H_LEN),  # J1 → J0
        ('R08',   2,  3, H_CAP, H_LEN),  # J2 → J3
        ('R09',   3,  2, H_CAP, H_LEN),  # J3 → J2
        ('R14',   4,  5, H_CAP, H_LEN),  # J4 → J5
        ('R15',   5,  4, H_CAP, H_LEN),  # J5 → J4

        # ── Internal: Vertical left (J0 ↕ J2 ↕ J4) ───────────────
        ('R18',   0,  2, V_CAP, V_LEN),  # J0 ↓ J2
        ('R19',   2,  0, V_CAP, V_LEN),  # J2 ↑ J0
        ('R20',   2,  4, V_CAP, V_LEN),  # J2 ↓ J4
        ('R21',   4,  2, V_CAP, V_LEN),  # J4 ↑ J2

        # ── Internal: Vertical right (J1 ↕ J3 ↕ J5) ──────────────
        ('R22',   1,  3, V_CAP, V_LEN),  # J1 ↓ J3
        ('R23',   3,  1, V_CAP, V_LEN),  # J3 ↑ J1
        ('R24',   3,  5, V_CAP, V_LEN),  # J3 ↓ J5
        ('R25',   5,  3, V_CAP, V_LEN),  # J5 ↑ J3
    ]
    for rid, frm, to, cap, length in road_specs:
        net.add_road(Road(rid, frm, to, cap, length))

    # 3. SOURCES & SINKS
    sinks = [9, 10, 11]  # The new combined sink IDs
    
    # Note: Multiplying merged source rates by 2 to keep total traffic volume identical to before
    net.add_source(TrafficSource('S1_S4', 6, destinations=sinks, rate=SPAWN_RATE * 2, mode=SPAWN_MODE))
    net.add_source(TrafficSource('S2_S5', 7, destinations=sinks, rate=SPAWN_RATE * 2, mode=SPAWN_MODE))
    net.add_source(TrafficSource('S3',    8, destinations=sinks, rate=SPAWN_RATE, mode=SPAWN_MODE))

    net.add_sink(Sink('K2',    9))
    net.add_sink(Sink('K3_K4', 10))
    net.add_sink(Sink('K1_K5', 11))

    return net

if __name__ == '__main__':
    net = build_network()
    engine = SimulationEngine(net, total_steps=TOTAL_STEPS, dt=DT,
                              vehicle_speed=VEHICLE_SPEED,
                              congestion_factor=CONGESTION_FACTOR)
    stats = engine.run()

    metrics = Statistics(stats, net, total_steps=TOTAL_STEPS, dt=DT)
    metrics.summary()

    viz = Visualizer(net, engine.snapshots, stats, engine.dest_colors)
    viz.animate('output/simulation.gif', fps=8, step=1)
    viz.plot_statistics(metrics.results, 'output/stats.png')
    print("\nAll outputs saved to output/")