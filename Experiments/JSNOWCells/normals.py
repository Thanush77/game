"""The engine's table of 162 directions (anorms.h) as 486 little-endian floats: normals.py anorms.h OUT.bin"""
import re, sys
import numpy as np
n = np.array(re.findall(r'\{\s*(-?[\d.]+)f?,\s*(-?[\d.]+)f?,\s*(-?[\d.]+)f?\s*\}', open(sys.argv[1]).read()), '<f4')
assert n.shape == (162, 3), n.shape
open(sys.argv[2], 'wb').write(n.tobytes())
