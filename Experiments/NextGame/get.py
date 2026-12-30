# The scene's free parts: models with credit (cast.txt), scans and sky from Poly Haven (CC0). get.py DIR
import json,os,sys,urllib.request as U
O=sys.argv[1]; UA={'User-Agent':'nextgame/1.0'}
def get(u,p):
    if os.path.exists(p) and os.path.getsize(p): return
    os.makedirs(os.path.dirname(p),exist_ok=True); open(p+'.part','wb').write(U.urlopen(U.Request(u,headers=UA),timeout=300).read()); os.replace(p+'.part',p)
W={'strong','solani','combo','hero','pants','scary','deadhead','crawler','zombie','void','bike','neon','oldres','hotel','apoc','props','office2','solus','postwar','block','deadend','far'}
for l in open(os.path.join(os.path.dirname(__file__),'cast.txt')):
    n,p=l.split()
    if n in W: get(f'https://huggingface.co/datasets/allenai/objaverse/resolve/main/glbs/{p}.glb',f'{O}/{n}.glb')
def files(a): return json.load(U.urlopen(U.Request('https://api.polyhaven.com/files/'+a,headers=UA),timeout=60))
for t in ['rocky_terrain_02','aerial_rocks_02','rock_face_03','snow_02','brown_mud_leaves_01','cliff_side']:
    try:
        f=files(t)
        for k,n in(('Diffuse','diff'),('nor_gl','nor'),('Rough','rough'),('Displacement','disp')):
            if k in f: get(f[k]['2k']['jpg']['url'],f'{O}/tex/{t}_{n}.jpg')
    except Exception as e: print('WARNING',t,e)
for h in ['kloppenheim_06_puresky','belfast_sunset_puresky','overcast_soil_puresky','qwantani_dusk_2_puresky','kloofendal_43d_clear_puresky','sunflowers_puresky','table_mountain_2_puresky']:
    try: get(files(h)['hdri']['4k' if h.startswith(('klop','belf')) else '2k']['hdr']['url'],f'{O}/hdr/{h}.hdr')
    except Exception as e: print('WARNING',h,e)
for m in ['grass_medium_01','rock_moss_set_01','rock_moss_set_02','boulder_01','rock_07','rock_09','dead_tree_trunk','namaqualand_boulder_02','namaqualand_boulder_05','tree_stump_01']:
    try:
        g=files(m)['gltf']; g=(g.get('2k') or g['1k'])['gltf']; get(g['url'],f'{O}/models/{m}/{m}.gltf')
        for r,e in g['include'].items(): get(e['url'],f'{O}/models/{m}/{r}')
    except Exception as e: print('WARNING',m,e)
