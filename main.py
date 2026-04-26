"""
main.py — "Dual-Path Diamond" network topology.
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
TOTAL_STEPS       = 150
DT                = 1.0
VEHICLE_SPEED     = 0.3
SPAWN_RATE        = 0.5     # higher rate to stress the network
SPAWN_MODE        = 'poisson'
CONGESTION_FACTOR = 3.0
# ═══════════════════════════════════════════════════════

#
#  Network Layout (planar, 7 junctions, 10 roads):
#
#   J0(src) ──R0──► J1 ──R2──► J3 ──R5──► J5(sink)
#   (0,3)    (3,5)  │  (7,5)   │  (11,5)
#                   R4          R7
#                   ▼           ▼
#   J0(src) ──R1──► J2 ──R3──► J4 ──R6──► J6(sink)
#   (0,3)    (3,1)  │  (7,1)       (11,1)
#                   R8(diag)   R9(diag)
#                   └──────────►J3    └──────►J5
#
#  Primary routes (static shortest path):
#    J0→J5:  J0─R0─J1─R2─J3─R5─J5  (len=11.6)
#    J0→J6:  J0─R1─J2─R3─J4─R6─J6  (len=11.2)
#
#  Congestion-activated routes:
#    R4: J1→J2  (top-down connector)
#    R7: J3→J4  (cross connector)
#    R8: J2→J3  (diagonal bypass)
#    R9: J4→J5  (lower-to-upper sink)
#

def build_network() -> Network:
    net = Network()

    junction_specs = [
        (0, 'source', 0,  3),
        (1, '3-way',  3,  5),
        (2, '4-way',  3,  1),
        (3, '4-way',  7,  5),
        (4, '4-way',  7,  1),
        (5, 'sink',  11,  5),
        (6, 'sink',  11,  1),
    ]
    for jid, jtype, x, y in junction_specs:
        net.add_junction(Junction(jid, jtype, x, y))

    road_specs = [
        ('R0', 0, 1, 5, 3.6),   # J0 → J1  upper entry
        ('R1', 0, 2, 5, 3.2),   # J0 → J2  lower entry
        ('R2', 1, 3, 5, 4.0),   # J1 → J3  upper corridor
        ('R3', 2, 4, 5, 4.0),   # J2 → J4  lower corridor
        ('R4', 1, 2, 4, 4.0),   # J1 → J2  top-down connector [congestion-activated]
        ('R5', 3, 5, 5, 4.0),   # J3 → J5  upper exit (sink)
        ('R6', 4, 6, 5, 4.0),   # J4 → J6  lower exit (sink)
        ('R7', 3, 4, 4, 4.0),   # J3 → J4  cross connector [congestion-activated]
        ('R8', 2, 3, 4, 5.7),   # J2 → J3  diagonal bypass [congestion-activated]
        ('R9', 4, 5, 4, 5.7),   # J4 → J5  lower-to-upper sink [congestion-activated]
    ]
    for rid, frm, to, cap, length in road_specs:
        net.add_road(Road(rid, frm, to, cap, length))

    net.add_source(TrafficSource('SRC0', 0, destinations=[5, 6],
                                 rate=SPAWN_RATE, mode=SPAWN_MODE))
    net.add_sink(Sink('SINK5', 5))
    net.add_sink(Sink('SINK6', 6))
    return net


if __name__ == '__main__':
    net = build_network()
    engine = SimulationEngine(net, total_steps=TOTAL_STEPS, dt=DT,
                              vehicle_speed=VEHICLE_SPEED,
                              congestion_factor=CONGESTION_FACTOR)
    stats  = engine.run()

    metrics = Statistics(stats, net, total_steps=TOTAL_STEPS, dt=DT)
    metrics.summary()

    viz = Visualizer(net, engine.snapshots, stats, engine.dest_colors)
    viz.animate('output/simulation.gif', fps=10, step=2)
    viz.plot_statistics(metrics.results, 'output/stats.png')
    print("\nAll outputs saved to output/")
