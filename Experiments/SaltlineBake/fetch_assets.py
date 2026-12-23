# SALTLINE bake, step 2: download the scanned materials, models and sky from Poly Haven (CC0) into ASSETS_DIR.
# python3 fetch_assets.py ASSETS_DIR
import json, os, sys, urllib.request

out = sys.argv[1]
TEX = ['aerial_grass_rock', 'bark_brown_02', 'asphalt_02', 'damp_beach_sand', 'coast_sand_rocks_02', 'forest_ground_04', 'brown_mud_02', 'gravel_road', 'coast_land_rocks_01']
MOD = ['grass_medium_01', 'grass_medium_02', 'shrub_02', 'shrub_03', 'shrub_04', 'wild_rooibos_bush', 'fern_02', 'rock_07', 'boulder_01', 'coast_rocks_01', 'coast_rocks_02', 'island_tree_01', 'island_tree_02', 'island_tree_03', 'fir_tree_01', 'shrub_01', 'fern_01', 'calathea_orbifolia_01', 'anthurium_botany_01', 'pachira_aquatica_01', 'tree_small_02', 'rock_face_01', 'rock_face_02', 'coast_line_01',
       # 23 December: more of Poly Haven's scans that belong on a tropical coast (cliffs and shore rocks of its 'smugglers cove' set, ground cover and
       # weeds, roots, dead wood, a flowering tree); a name that is not there is skipped with a warning
       'coast_land_rocks_02', 'coast_land_rocks_03', 'coast_land_rocks_04', 'coast_line_02', 'coast_rocks_03', 'coast_rocks_05',
       'sand_rocks_small_01', 'rock_09', 'stone_01', 'grass_bermuda_01', 'weed_plant_02', 'nettle_plant', 'periwinkle_plant', 'shrub_sorrel_01', 'celandine_01', 'dandelion_01',
       'root_cluster_01', 'root_cluster_02', 'single_root', 'dead_tree_trunk', 'dead_tree_trunk_02', 'tree_stump_01', 'dry_branches_medium_01', 'bark_debris_01', 'jacaranda_tree']
HDR = 'kloppenheim_06_puresky'      # cumulus with dark bases over a warm horizon, the sun low behind one and throwing rays (chosen from skies_preview.py's strips)
UA = {'User-Agent': 'saltline-bake/1.0'}


def get(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=300) as r, open(path + '.part', 'wb') as f:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
    os.replace(path + '.part', path)


def files(asset):
    req = urllib.request.Request('https://api.polyhaven.com/files/' + asset, headers=UA)
    return json.load(urllib.request.urlopen(req, timeout=60))


for t in TEX:
    try:
        f = files(t)
        for key, name in (('Diffuse', 'diff'), ('nor_gl', 'nor'), ('Rough', 'rough')):
            e = f[key]['2k']['jpg']
            get(e['url'], os.path.join(out, 'tex', f'{t}_{name}.jpg'))
    except Exception as ex:
        print('WARNING texture', t, 'not available:', ex)
# man-made things along the road (parts/p41_life.py), all at 1k
PROPS = ['ocean_buoy', 'concrete_road_barrier', 'old_tyre', 'plastic_crate_01', 'wooden_crate_02', 'Barrel_01', 'wooden_barrels_01', 'metal_jerrycan',
         'painted_wooden_bench', 'wooden_picnic_table', 'metal_trash_can', 'utility_box_01', 'water_manhole_cover', 'wooden_bucket_01', 'propane_tank', 'trashbag', 'stone_fire_pit']
TEX2 = ['rusty_corrugated_iron', 'weathered_planks', 'blue_painted_planks', 'concrete_wall_008', 'weathered_brown_planks', 'wood_peeling_paint_weathered', 'distressed_painted_planks', 'green_rough_planks', 'thatch_roof_angled']
for t in TEX2:
    try:
        f = files(t)
        for key, name in (('Diffuse', 'diff'), ('nor_gl', 'nor'), ('Rough', 'rough')):
            try:
                e = (f[key].get('1k') or f[key]['2k'])['jpg']; get(e['url'], os.path.join(out, 'tex', f'{t}_{name}.jpg'))
            except Exception as ex: print('WARNING texture', t, key, ex)
    except Exception as ex:
        print('WARNING texture', t, 'not available:', ex)
for m in PROPS:
    try:
        fm = files(m)['gltf']; g = (fm.get('1k') or fm.get('2k') or next(iter(fm.values())))['gltf']
        d = os.path.join(out, 'models', m)
        get(g['url'], os.path.join(d, m + '.gltf'))
        for rel, inc in g.get('include', {}).items():
            get(inc['url'], os.path.join(d, rel))
    except Exception as ex:
        print('WARNING model', m, 'not available:', ex)
for m in MOD:
    try:
        # (the small things, set out by the thousand, at 1k: with everything at 2k the path tracer ran out of the runner's memory)
        SMALL = ('fir_tree_01', 'grass_bermuda_01', 'weed_plant_02', 'nettle_plant', 'periwinkle_plant', 'shrub_sorrel_01', 'celandine_01', 'dandelion_01', 'root_cluster_01', 'root_cluster_02', 'single_root', 'dry_branches_medium_01', 'bark_debris_01', 'stone_01', 'rock_09', 'sand_rocks_small_01', 'tree_stump_01',
                 # (23 December, measured in a frame's own log: Blender held 12.3 GB and the path tracer 6 GB more of the runner's 16 GB, and
                 #  frames were cut off at the start of the render whenever anyone added anything. The plants a person could step over, the
                 #  rocks of the shore and the dead wood go to 1k as well, 2 mm a texel on a plant a metre across; trees and rock faces stay.)
                 'grass_medium_01', 'grass_medium_02', 'shrub_01', 'shrub_02', 'shrub_03', 'shrub_04', 'wild_rooibos_bush', 'fern_02', 'calathea_orbifolia_01',
                 'anthurium_botany_01', 'rock_07', 'boulder_01', 'coast_rocks_01', 'coast_rocks_02', 'coast_rocks_03', 'coast_rocks_05', 'coast_land_rocks_02',
                 'coast_land_rocks_03', 'coast_land_rocks_04', 'coast_line_01', 'coast_line_02', 'dead_tree_trunk', 'dead_tree_trunk_02', 'jacaranda_tree')
        fm = files(m)['gltf']; g = ((fm.get('1k') or fm['2k']) if m in SMALL else fm['2k'])['gltf']
        d = os.path.join(out, 'models', m)
        get(g['url'], os.path.join(d, m + '.gltf'))
        for rel, inc in g.get('include', {}).items():
            get(inc['url'], os.path.join(d, rel))
    except Exception as ex:
        print('WARNING model', m, 'not available:', ex)
# Daylight (from 22 December): a real mid-day sky with the sun high and broken cumulus; the sunset sky is kept as the last fallback.
# SKY_NAME picks another Poly Haven pure sky by name.
DAY_SKIES = ('kloofendal_48d_partly_cloudy_puresky', 'sunflowers_puresky', 'autumn_field_puresky')
for _h in ((os.environ['SKY_NAME'],) if os.environ.get('SKY_NAME') else ()) + DAY_SKIES + (HDR,):   # pure sky only: a photo sky with ground in it shows that ground on the horizon
    try:
        e = files(_h)['hdri'][os.environ.get('SKY_RES', '8k')]['hdr']; get(e['url'], os.path.join(out, 'sky.hdr')); open(os.path.join(out, 'sky.txt'), 'w').write(_h); print('sky', _h); break
    except Exception as ex:
        print('WARNING sky', _h, ex)
print('assets ready in', out)
