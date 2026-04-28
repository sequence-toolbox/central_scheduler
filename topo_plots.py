import json

from star_generator import main as star_gen
from bottleneck_generator import main as bottleneck_gen
from caveman_generator import main as caveman_gen
from grid_generator import main as grid_gen

with open('template.json', 'r') as f:
    template = json.load(f)

g, g_to_name = star_gen(25, 10, 0.0002, 1, 'star_topo', 'config', 1000e12, 'bell_diagonal', template, True, True)  # ty:ignore[unresolved-reference]

g, g_to_name = bottleneck_gen(12, 13, 10,0.0002,1, 'bottleneck-25', 'config', 1000e12, 'bell_diagonal', template, True, True)

g, g_to_name = caveman_gen(5,5, 10, 0.0002, 1, 'caveman', 'config', 1000e12, 'bell_diagonal', template, True, True)

g, g_to_name = grid_gen(5, 5, 10, 0.0002,1, 'grid', 'config', 1000e12, 'bell_diagonal', template, True, True)