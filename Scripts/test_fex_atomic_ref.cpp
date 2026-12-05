// Original tests for the compatibility adapter; no game or guest execution.
#include "FEXAtomicRef.h"
#include <cstdio>
#include <thread>
#include <vector>

template<class T> void checkWidth() {
    alignas(16) T value = 4;
    PCGameCompat::AtomicRef<T> atom(value);
    assert(atom.load() == 4);
    atom.store(7, std::memory_order_release);
    assert(atom.load(std::memory_order_acquire) == 7);
    T expected = 1;
    assert(!atom.compare_exchange_strong(expected, 9));
    assert(expected == 7 && atom.load() == 7);
    assert(atom.compare_exchange_strong(expected, 9, std::memory_order_acq_rel));
    expected = 8;
    assert(!atom.compare_exchange_strong(expected, 10, std::memory_order_release));
    assert(expected == 9);
    assert(atom.compare_exchange_strong(expected, 10, std::memory_order_release));
    expected = 10;
    while (!atom.compare_exchange_weak(expected, 12, std::memory_order_acq_rel, std::memory_order_acquire)) {}
    assert(atom.fetch_add(3, std::memory_order_relaxed) == 12);
    assert(atom.fetch_sub(2) == 15);
    assert(atom.load() == 13);
}

template<class T> void checkContention() {
    alignas(16) T count = 0;
    std::vector<std::thread> workers;
    for (int n = 0; n < 4; ++n) workers.emplace_back([&] {
        PCGameCompat::AtomicRef<T> atom(count);
        for (int i = 0; i < 25000; ++i) atom.fetch_add(1, std::memory_order_relaxed);
    });
    for (auto &worker : workers) worker.join();
    assert(PCGameCompat::AtomicRef<T>(count).load() == 100000);
}

void checkPublication() {
    alignas(4) uint32_t ready = 0;
    uint64_t payload = 0;
    std::thread writer([&] {
        payload = 0x123456789ABCDEF0ULL;
        PCGameCompat::AtomicRef<uint32_t>(ready).store(1, std::memory_order_release);
    });
    std::thread reader([&] {
        while (!PCGameCompat::AtomicRef<uint32_t>(ready).load(std::memory_order_acquire)) std::this_thread::yield();
        assert(payload == 0x123456789ABCDEF0ULL);
    });
    writer.join(); reader.join();
}

int main() {
    checkWidth<uint8_t>(); checkWidth<uint16_t>(); checkWidth<uint32_t>();
    checkWidth<uint64_t>(); checkWidth<__uint128_t>();
    checkContention<uint32_t>(); checkContention<uint64_t>(); checkContention<__uint128_t>();
    checkPublication();
    std::puts("PASS: 8/16/32/64/128-bit atomic operations, failed/successful CAS, contention and release/acquire publication.");
}
