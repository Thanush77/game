// Link-only check of the candidate's public context API. Never called by the
// application or executed by the build. An unresolved host bridge is a failure,
// not an invitation to supply a function that pretends to implement it.
#include <FEXCore/Core/Context.h>

extern "C" __attribute__((visibility("default")))
int pcgame_fex_link_check(const FEXCore::HostFeatures *features) {
    auto context = FEXCore::Context::Context::CreateNewContext(*features);
    return context ? 1 : 0;
}
