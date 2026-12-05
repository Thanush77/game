// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <cstddef>
#include <cstdint>
#include <list>
#include <memory>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>

namespace hallow::reuse {

// Executor-side prototype, not a graphics driver or a source of compute capacity.
// The adapter must track every write/alias, establish the proof flags, and finish
// before exposing an output to consumers. All calls belong to one owner thread.
using Resource = std::uint64_t;
using View = std::uint64_t;
enum Proof : std::uint32_t {
    CompleteDependencies = 1, FullOverwrite = 2,
    Deterministic = 4, AllEffectsTracked = 8,
    RequiredProof = 15
};
enum Effect : std::uint32_t {
    Query = 1, Predication = 2, UAV = 4, Atomics = 8,
    DepthStencil = 16, Blending = 32, StreamOutput = 64,
    InitialTargetRead = 128, Unknown = 256
};
struct Request {
    // Exact bytes of the driver/compiler/shaders, constants/draw and all relevant
    // state. Hash equality alone is never used as an equivalence decision.
    std::string implementation, pipeline, arguments;
    std::vector<View> inputs;
    View destination = 0;
    std::uint32_t proof = 0, effects = 0;
};
struct Output {
    virtual ~Output() = default;
    virtual std::size_t bytes() const noexcept = 0;
    // Immutable resident allocation charge, including driver padding where known.
    virtual std::size_t residentBytes() const noexcept { return bytes(); }
};
struct Ticket { std::uint64_t owner = 0, serial = 0; };
enum class Disposition { Bypass, Miss, Hit };
struct Decision {
    Disposition disposition = Disposition::Bypass;
    std::string reason;
    Ticket ticket;
    std::shared_ptr<const Output> output;
};
struct Completion {
    bool accepted = false, stored = false;
    std::string reason;
};
struct Statistics {
    std::uint64_t hits=0, misses=0, bypasses=0, stores=0, evictions=0,
        invalidations=0, rejectedCompletions=0;
    std::size_t residentBytes=0, entries=0, pending=0;
};

class Engine final {
public:
    explicit Engine(std::size_t byteBudget, std::size_t entryLimit=8);
    Engine(const Engine&) = delete;
    Engine& operator=(const Engine&) = delete;
    Resource createResource(std::size_t bytes, std::string descriptor);
    View createView(Resource resource, std::string descriptor);
    void write(View view); // Entire backing resource invalidated, including aliases.
    void destroy(Resource resource);
    void unknownWrite(); // Unknown write scope: invalidate everything.
    void reset(); // Device/session reset: drop resources, views, cache and tickets.
    void clearCache();
    Decision prepare(const Request& request);
    Completion finish(Ticket ticket, std::shared_ptr<const Output> rendered={});
    void abandon(Ticket ticket);
    Statistics statistics() const;
private:
    struct Backing { std::size_t bytes; std::uint64_t generation=1; std::string descriptor; };
    struct Alias { Resource backing; std::string descriptor; };
    struct Version { Resource backing; std::uint64_t generation; };
    struct Entry {
        std::string key;
        std::shared_ptr<const Output> output;
        std::vector<Resource> dependencies;
        std::size_t admittedBytes;
    };
    struct Pending {
        std::string key;
        std::vector<Version> versions;
        std::vector<Resource> dependencies;
        Resource destination;
        std::shared_ptr<const Output> hit;
        std::uint64_t epoch;
    };
    void checkThread() const;
    void bump(Resource resource);
    void invalidate(Resource resource);
    void erase(std::list<Entry>::iterator iterator, bool eviction);
    void trim();
    std::size_t budget_, limit_, resident_=0;
    std::uint64_t owner_, nextResource_=1, nextView_=1, nextTicket_=1, epoch_=1;
    std::thread::id thread_;
    std::unordered_map<Resource,Backing> resources_;
    std::unordered_map<View,Alias> views_;
    std::unordered_map<std::uint64_t,Pending> pending_;
    std::list<Entry> entries_;
    Statistics counts_;
};
} // namespace hallow::reuse
