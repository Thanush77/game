#include "../ThirdParty/Compat/WineIOSPresentation.h"
#include "../ThirdParty/Compat/WineIOSRenderGate.h"
#include <assert.h>
#include <stdatomic.h>
#include <stdio.h>
#include <unistd.h>

static PCWineRenderGate gate = PC_WINE_RENDER_GATE_INITIALIZER;
static atomic_uint attempts, commits;
static atomic_int stop;

static void *render_worker(void *unused)
{
    (void)unused;
    while (!atomic_load(&stop)) {
        atomic_fetch_add(&attempts, 1);
        pc_wine_render_gate_begin(&gate);
        atomic_fetch_add(&commits, 1);
        pc_wine_render_gate_end(&gate);
        usleep(100);
    }
    return NULL;
}

int main(void)
{
    /* Older/fixture hosts without lifecycle installation still render. */
    pc_wine_render_gate_pause(&gate);
    pc_wine_render_gate_end(&gate);
    pc_wine_render_gate_begin(&gate);
    gate.enabled = 1;
    gate.active = 0;
    pc_wine_render_gate_end(&gate);

    pthread_t workers[4];
    for (int i = 0; i < 4; ++i) assert(!pthread_create(&workers[i], NULL, render_worker, NULL));
    for (unsigned i = 0; i < 5000 && atomic_load(&attempts) < 4; ++i) usleep(1000);
    assert(atomic_load(&attempts) >= 4);
    assert(atomic_load(&commits) == 0);
    for (int transition = 0; transition < 100; ++transition) {
        unsigned before = atomic_load(&commits);
        pc_wine_render_gate_resume(&gate);
        for (unsigned i = 0; i < 5000 && atomic_load(&commits) == before; ++i) usleep(1000);
        assert(atomic_load(&commits) > before);
        pc_wine_render_gate_pause(&gate);
        unsigned closed = atomic_load(&commits);
        pc_wine_render_gate_end(&gate);
        usleep(2000);
        assert(atomic_load(&commits) == closed);
        /* Repeated notifications must neither open the gate nor add waits. */
        pc_wine_render_gate_pause(&gate);
        pc_wine_render_gate_end(&gate);
        assert(atomic_load(&commits) == closed);
    }
    atomic_store(&stop, 1);
    pc_wine_render_gate_resume(&gate);
    for (int i = 0; i < 4; ++i) assert(!pthread_join(workers[i], NULL));

    /* A small Windows client now occupies the whole available height, not
     * its original fraction of a 1280x720 virtual desktop. HUD stays intact. */
    PCWinePresentationRect fit = pc_wine_game_fit(956, 440, 800, 600);
    assert(fabs(fit.height - 440) < 0.001);
    assert(fabs(fit.width - 586.6666667) < 0.001 && fabs(fit.x - 184.6666667) < 0.001);
    fit = pc_wine_game_fit(956, 440, 1280, 720);
    assert(fabs(fit.height - 440) < 0.001 && fabs(fit.width - 782.2222222) < 0.001);
    fit = pc_wine_game_fit(440, 956, 1280, 720);
    assert(fabs(fit.width - 440) < 0.001 && fit.y > 0);
    assert(pc_wine_game_fit(0, 440, 800, 600).width == 0);
    assert(pc_wine_game_fit(956, 440, NAN, 600).width == 0);
    puts("PASS: four rendering workers, 100 pause/resume transitions, no inactive commits, small/16:9/rotated/invalid fullscreen geometry");
    return 0;
}
