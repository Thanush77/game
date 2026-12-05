// SPDX-License-Identifier: MIT
// Original compatibility adapter for the integral atomic_ref operations used
// by the pinned FEXCore. Not a general replacement for std::atomic_ref.
// Clang's __atomic builtins operate on the original object without casting it
// to std::atomic<T> (which would violate that type's object lifetime).
#pragma once
#include <atomic>
#include <cassert>
#include <cstdint>
#include <type_traits>

namespace PCGameCompat {
#if defined(__cpp_lib_atomic_ref) && __cpp_lib_atomic_ref >= 201806L
template<class T> using AtomicRef = std::atomic_ref<T>;
#else
constexpr int atomicOrder(std::memory_order order) noexcept {
    switch (order) {
    case std::memory_order_relaxed: return __ATOMIC_RELAXED;
    case std::memory_order_consume: return __ATOMIC_CONSUME;
    case std::memory_order_acquire: return __ATOMIC_ACQUIRE;
    case std::memory_order_release: return __ATOMIC_RELEASE;
    case std::memory_order_acq_rel: return __ATOMIC_ACQ_REL;
    case std::memory_order_seq_cst: return __ATOMIC_SEQ_CST;
    }
    __builtin_trap();
}

constexpr std::memory_order failureOrder(std::memory_order order) noexcept {
    return order == std::memory_order_acq_rel ? std::memory_order_acquire :
           order == std::memory_order_release ? std::memory_order_relaxed : order;
}

template<class T> class AtomicRef {
    static_assert(std::is_integral_v<T> || std::is_same_v<T, __uint128_t> || std::is_same_v<T, __int128_t>);
    static_assert(!std::is_const_v<T> && !std::is_volatile_v<T>);
    T *value;
public:
    // All supported integral widths require natural alignment. The caller
    // retains the same lifetime/alignment/atomic-only access obligations.
    static constexpr auto required_alignment = sizeof(T);
    static constexpr bool is_always_lock_free = __atomic_always_lock_free(sizeof(T), nullptr);
    static_assert(is_always_lock_free, "FEX adapter requires lock-free target atomics");
    explicit AtomicRef(T &object) noexcept : value(&object) {
        assert(reinterpret_cast<uintptr_t>(value) % required_alignment == 0);
    }
    T load(std::memory_order order = std::memory_order_seq_cst) const noexcept {
        assert(order != std::memory_order_release && order != std::memory_order_acq_rel);
        return __atomic_load_n(value, atomicOrder(order));
    }
    void store(T desired, std::memory_order order = std::memory_order_seq_cst) const noexcept {
        assert(order == std::memory_order_relaxed || order == std::memory_order_release || order == std::memory_order_seq_cst);
        __atomic_store_n(value, desired, atomicOrder(order));
    }
    bool compare_exchange_strong(T &expected, T desired, std::memory_order success, std::memory_order failure) const noexcept {
        assert(failure != std::memory_order_release && failure != std::memory_order_acq_rel);
        return __atomic_compare_exchange_n(value, &expected, desired, false, atomicOrder(success), atomicOrder(failure));
    }
    bool compare_exchange_strong(T &expected, T desired, std::memory_order order = std::memory_order_seq_cst) const noexcept {
        return compare_exchange_strong(expected, desired, order, failureOrder(order));
    }
    bool compare_exchange_weak(T &expected, T desired, std::memory_order success, std::memory_order failure) const noexcept {
        assert(failure != std::memory_order_release && failure != std::memory_order_acq_rel);
        return __atomic_compare_exchange_n(value, &expected, desired, true, atomicOrder(success), atomicOrder(failure));
    }
    bool compare_exchange_weak(T &expected, T desired, std::memory_order order = std::memory_order_seq_cst) const noexcept {
        return compare_exchange_weak(expected, desired, order, failureOrder(order));
    }
    T fetch_add(T operand, std::memory_order order = std::memory_order_seq_cst) const noexcept {
        return __atomic_fetch_add(value, operand, atomicOrder(order));
    }
    T fetch_sub(T operand, std::memory_order order = std::memory_order_seq_cst) const noexcept {
        return __atomic_fetch_sub(value, operand, atomicOrder(order));
    }
};
#endif
} // namespace PCGameCompat
