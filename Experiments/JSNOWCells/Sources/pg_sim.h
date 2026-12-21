// Proving Ground: the rules of the test game (people, animals, cars, shooting, collisions, loose objects).
// One deterministic simulation, shared by every build: the Windows PC game, the Linux test runner and the iPhone (JSNOW).
// Same inputs and seed give the same state hash on every machine (build with -ffp-contract=off, no fast-math).
// Units: inches, z up (the engine's units). Fixed step 1/60 s.
#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

typedef struct PGWorld PGWorld;

typedef struct {
    // occupancy: open voxels, bit (x + nx*(y + ny*z)) little-endian per byte; voxel size in inches
    const uint8_t *openBits; int32_t nx, ny, nz; float originX, originY, originZ, voxel;
    const float *triangles; int32_t triangleCount;            // 9 floats per triangle (world collision, bullets)
    float spawnX, spawnY, spawnZ;                             // a point on the floor the people may walk (picks the level)
    uint32_t seed;
    int32_t civilians, soldiersPerTeam, animals, cars, props;
} PGConfig;

typedef struct { float eyeX, eyeY, eyeZ, yawDeg, pitchDeg; int32_t firing; } PGPlayer;

enum { PG_HUMAN = 1, PG_ANIMAL = 2, PG_CAR = 3, PG_PROP = 4, PG_TRACER = 5, PG_IMPACT = 6, PG_FIRE = 7, PG_SLASH = 8, PG_BLAST = 9 };
enum { PG_CLIP_IDLE = 0, PG_CLIP_WALK = 1, PG_CLIP_RUN = 2, PG_CLIP_DEATH = 3, PG_CLIP_AIM = 4 };

typedef struct {
    int32_t kind, variant, clip, team;   // team: 0 civilian, 1 red, 2 blue
    float time;                          // seconds into the clip (death: seconds since falling)
    float x, y, z, yaw, pitch, roll;     // degrees
    float ex, ey, ez, extra;             // tracer end point / impact normal; extra: car speed or tracer age
} PGDraw;

typedef struct {
    int64_t ticks; int32_t humans, alive, animals, cars, props;
    int64_t shots, hits, kills, carHits, collisions, raycasts;
    double lastStepMs, meanStepMs, maxStepMs;
    uint64_t hash;
} PGStats;

PGWorld *pg_create(const PGConfig *config);
void pg_step(PGWorld *w, const PGPlayer *player);            // one 1/60 s step
int32_t pg_draws(PGWorld *w, PGDraw *out, int32_t capacity);  // everything that moves, for drawing
void pg_stats(PGWorld *w, PGStats *out);
const char *pg_error(void);                                  // why pg_create returned NULL
void pg_destroy(PGWorld *w);

// ---- Open world (the Witcher-profile test): a large valley, people and animals that come and go around the player --------
// Ground from a height grid; the population lives in a ring round the player and is replaced as the player travels.
// Teams: 0 villager, 1 guard, 2 bandit, 3 swamp monster. Animal variants: 0 wolf, 1 deer, 2 dog. Cars are horse carts.
typedef struct OWWorld OWWorld;
typedef struct {
    const float *triangles; int32_t triangleCount;                  // world collision (bolts, line of sight)
    const float *height; int32_t hnx, hny; float hox, hoy, hstep;    // ground height (inches), row by row from (hox, hoy)
    const float *obstacles; int32_t obstacleCount;                  // x, y, radius: trees, rocks, posts, stalls
    const float *boxes; int32_t boxCount;                           // houses: centre x, y, axis x, y, half length, half depth
    const float *road; int32_t roadCount, townFrom, townTo;         // x, y, z about every 2 m (a closed loop); the village stretch
    float waterLevel, swampX, swampY, swampR, campX, campY;
    float merchantX, merchantY, merchantYaw;                        // a villager who waits at the market stall (dialogue close-up)
    float spawnX, spawnY;
    uint32_t seed; int32_t humans, animals, carts, props;
    float bossX, bossY;                                              // a giant boss in an arena (both 0: none)
} OWConfig;
typedef struct { float eyeX, eyeY, eyeZ, yawDeg, dayHours; int32_t onFoot; } OWPlayer;      // onFoot: 0 riding, 1 on foot, 2 flying
// Explicit input for the shared test-world skeleton. Zero actions is idle,
// never automatic combat. These are test-world actions, not GTA title rules.
enum { OW_INPUT_MELEE = 1, OW_INPUT_BOLT = 2, OW_INPUT_PUSH = 4, OW_INPUT_BURN = 8 };
typedef struct { uint32_t actions; float pitchUpDeg; } OWInput;
enum { OW_SWING = 1, OW_CLASH, OW_HIT, OW_BOLT, OW_IGNI, OW_AARD, OW_DEATH, OW_HOWL, OW_BURN, OW_SCREAM, OW_BITE, OW_BARK };
typedef struct { int32_t type; float x, y, z; } OWEvent;
typedef struct {
    int64_t ticks; int32_t active, villagers, guards, bandits, monsters, wolves, deer, dogs, carts, burning, props;
    int64_t spawns, swings, meleeHits, clashes, bolts, igni, aard, kills, playerHits, collisions, raycasts;
    double lastStepMs, meanStepMs, maxStepMs; uint64_t hash;
    float bossHealth; int32_t bossAttacks;
} OWStats;
OWWorld *ow_create(const OWConfig *config);                         // NULL: see pg_error()
void ow_step(OWWorld *w, const OWPlayer *player);                   // one 1/60 s step
int32_t ow_step_input(OWWorld *w, const OWPlayer *player, const OWInput *input); // 0, or -1 before mutation for invalid input
int32_t ow_draws(OWWorld *w, PGDraw *out, int32_t capacity);
int32_t ow_events(OWWorld *w, OWEvent *out, int32_t capacity, int64_t *seq);   // events after *seq (sounds); advances *seq
void ow_stats(OWWorld *w, OWStats *out);
int32_t ow_clear(OWWorld *w, float x, float y, float z, float dx, float dy, float dz, float maxT);   // 1: nothing in the way
void ow_destroy(OWWorld *w);

// Versioned checkpoints of the custom shared world, not original GTA saves.
// All calls must be serialized with stepping/drawing on the world's owner queue.
// Size/write return byte count, restore returns 0. Error returns -1 (pg_error).
// Restore is atomic, requires the same world/configuration and rejects unknown
// versions, corrupt payloads and invalid state. Geometry is not duplicated.
int32_t ow_checkpoint_size(OWWorld *w);
int32_t ow_checkpoint_write(OWWorld *w, uint8_t *out, int32_t capacity);
int32_t ow_checkpoint_restore(OWWorld *w, const uint8_t *data, int32_t size);
int64_t ow_event_sequence(OWWorld *w); // skip historical sounds after restore

#ifdef __cplusplus
}
#endif
