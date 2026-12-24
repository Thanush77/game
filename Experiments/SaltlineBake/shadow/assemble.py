import numpy as np
z=np.load('/tmp/shadow/small.npz'); b=open('/tmp/shadow/body.b64').read(); n=open('/tmp/shadow/sky.b64').read(); V,T=len(z['V']),len(z['T']); assert len(b)==((V*6+T*6)+2)//3*4
s=open('/tmp/shadow/Shadow.head.swift').read().rstrip('\n')+'\n'+open('/tmp/shadow/tail.swift').read()
s+=f'\n    private static let bodyPoints = {V}, bodyTriangles = {T}\n    /// The share of the open sky a place on the road sees past the car: 148 x 52 places 5 cm apart, from 3.4 m behind, the left half.\n    private static let netData = "{n}"\n    /// The light body: points (x, y, z, 16 bits each, tenths of a millimetre), then triangles (16-bit numbers of points).\n    private static let bodyData = "{b}"\n}}\n'
open('/home/claude/w/shadow/Experiments/JSNOWCells/Sources/Shadow.swift','w').write(s); print(V,T,len(s))
