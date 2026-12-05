// SPDX-License-Identifier: GPL-3.0-or-later
#include "RenderReuse.h"
#include <algorithm>
#include <atomic>
#include <limits>
#include <stdexcept>
#include <utility>

namespace hallow::reuse {
namespace {
std::atomic<std::uint64_t> nextOwner{1};
constexpr std::size_t MaxObjects=4096, MaxViews=16384, MaxInputs=128,
    MaxSignature=65536, MaxPending=8;
std::uint64_t take(std::uint64_t& counter) {
    if (counter==std::numeric_limits<std::uint64_t>::max())
        throw std::overflow_error("reuse identity exhausted");
    return counter++;
}
void number(std::string& key, std::uint64_t value) {
    for (int i=0;i<8;++i) key.push_back(static_cast<char>((value>>(i*8))&255));
}
void field(std::string& key, const std::string& value) {
    number(key,value.size()); key.append(value);
}
}
Engine::Engine(std::size_t byteBudget,std::size_t entryLimit)
    :budget_(byteBudget),limit_(entryLimit),owner_(nextOwner.fetch_add(1)),thread_(std::this_thread::get_id()) {
    if (entryLimit==0 || entryLimit>256 || byteBudget==0 || owner_==0)
        throw std::invalid_argument("reuse limits");
}
void Engine::checkThread() const {
    if (thread_!=std::this_thread::get_id()) throw std::logic_error("reuse owner thread violation");
}
Resource Engine::createResource(std::size_t bytes,std::string descriptor) {
    checkThread();
    if (bytes==0 || descriptor.empty() || descriptor.size()>4096 || resources_.size()>=MaxObjects)
        throw std::invalid_argument("reuse resource bounds");
    const auto id=take(nextResource_);
    resources_.emplace(id,Backing{bytes,1,std::move(descriptor)}); return id;
}
View Engine::createView(Resource resource,std::string descriptor) {
    checkThread();
    if (!resources_.count(resource) || descriptor.empty() || descriptor.size()>4096 || views_.size()>=MaxViews)
        throw std::invalid_argument("reuse view bounds");
    const auto id=take(nextView_); views_.emplace(id,Alias{resource,std::move(descriptor)}); return id;
}
void Engine::erase(std::list<Entry>::iterator iterator,bool eviction) {
    resident_-=iterator->admittedBytes; entries_.erase(iterator);
    if (eviction) ++counts_.evictions;
}
void Engine::invalidate(Resource resource) {
    for (auto it=entries_.begin();it!=entries_.end();) {
        if (std::find(it->dependencies.begin(),it->dependencies.end(),resource)!=it->dependencies.end()) {
            auto old=it++; erase(old,false); ++counts_.invalidations;
        } else ++it;
    }
}
void Engine::bump(Resource resource) {
    auto& backing=resources_.at(resource);
    if (backing.generation==std::numeric_limits<std::uint64_t>::max())
        throw std::overflow_error("reuse generation exhausted");
    ++backing.generation; invalidate(resource);
}
void Engine::write(View view) {
    checkThread(); bump(views_.at(view).backing);
}
void Engine::destroy(Resource resource) {
    checkThread();
    if (!resources_.count(resource)) throw std::invalid_argument("unknown reuse resource");
    invalidate(resource); resources_.erase(resource);
    for (auto it=views_.begin();it!=views_.end();) {
        if (it->second.backing==resource) it=views_.erase(it); else ++it;
    }
}
void Engine::unknownWrite() {
    checkThread();
    if (epoch_==std::numeric_limits<std::uint64_t>::max()) throw std::overflow_error("reuse epoch exhausted");
    ++epoch_; counts_.invalidations+=entries_.size(); entries_.clear(); resident_=0;
    // Keep pending tokens until finish/abandon, so stale completion is rejected.
}
void Engine::reset() {
    checkThread(); unknownWrite(); resources_.clear(); views_.clear(); pending_.clear();
}
void Engine::clearCache() {
    checkThread(); unknownWrite();
}
void Engine::trim() {
    while (resident_>budget_ || entries_.size()>limit_) erase(std::prev(entries_.end()),true);
}
Decision Engine::prepare(const Request& request) {
    checkThread();
    auto bypass=[this](const char* why) { ++counts_.bypasses; Decision d; d.reason=why; return d; };
    if (request.proof!=RequiredProof) return bypass("incomplete dependency/effect proof");
    if (request.effects!=0) return bypass("unsupported observable effects");
    if (request.implementation.empty() || request.pipeline.empty() || request.arguments.empty() ||
        request.implementation.size()>MaxSignature || request.pipeline.size()>MaxSignature ||
        request.arguments.size()>MaxSignature || request.implementation.size()+request.pipeline.size()+request.arguments.size()>MaxSignature ||
        request.inputs.size()>MaxInputs) return bypass("signature bounds");
    const auto destination=views_.find(request.destination);
    if (destination==views_.end()) return bypass("unknown destination");
    if (pending_.size()>=MaxPending) return bypass("pending work bound");
    Pending pending; pending.destination=destination->second.backing; pending.epoch=epoch_;
    auto& target=resources_.at(pending.destination);
    field(pending.key,request.implementation); field(pending.key,request.pipeline); field(pending.key,request.arguments);
    number(pending.key,pending.destination); field(pending.key,target.descriptor); number(pending.key,target.bytes);
    field(pending.key,destination->second.descriptor); number(pending.key,request.inputs.size());
    pending.versions.push_back({pending.destination,target.generation});
    for (const auto view:request.inputs) {
        const auto alias=views_.find(view);
        if (alias==views_.end()) return bypass("unknown input dependency");
        const auto resource=alias->second.backing;
        if (resource==pending.destination) return bypass("read/write backing alias");
        const auto& backing=resources_.at(resource);
        number(pending.key,resource); number(pending.key,backing.generation);
        field(pending.key,backing.descriptor); field(pending.key,alias->second.descriptor);
        pending.versions.push_back({resource,backing.generation}); pending.dependencies.push_back(resource);
    }
    if (pending.key.size()>MaxSignature) return bypass("expanded signature bound");
    Decision decision; decision.disposition=Disposition::Miss; decision.reason="no valid resident result";
    for (auto it=entries_.begin();it!=entries_.end();++it) {
        if (it->key==pending.key) { // full byte equality, not just hash equality
            pending.hit=it->output; entries_.splice(entries_.begin(),entries_,it);
            decision.disposition=Disposition::Hit; decision.reason="exact key and tracked versions match";
            decision.output=pending.hit; break;
        }
    }
    if (decision.disposition==Disposition::Hit) ++counts_.hits; else ++counts_.misses;
    const auto serial=take(nextTicket_); decision.ticket={owner_,serial};
    pending_.emplace(serial,std::move(pending)); return decision;
}
Completion Engine::finish(Ticket ticket,std::shared_ptr<const Output> rendered) {
    checkThread();
    auto reject=[this](const char* why) { ++counts_.rejectedCompletions; return Completion{false,false,why}; };
    if (ticket.owner!=owner_) return reject("foreign completion ticket");
    const auto it=pending_.find(ticket.serial);
    if (it==pending_.end()) return reject("unknown or already consumed completion");
    auto pending=std::move(it->second); pending_.erase(it);
    if (pending.epoch!=epoch_) return reject("context changed during execution");
    for (const auto& version:pending.versions) {
        const auto backing=resources_.find(version.backing);
        if (backing==resources_.end() || backing->second.generation!=version.generation)
            return reject("resource changed during execution");
    }
    if (pending.hit && rendered) return reject("hit output cannot be replaced");
    // Call only after successful GPU completion; failure must abandon the token.
    bump(pending.destination);
    if (pending.hit) return {true,false,"resident result restored"};
    const auto expected=resources_.at(pending.destination).bytes;
    if (!rendered || rendered->bytes()!=expected || rendered->residentBytes()==0 || rendered->residentBytes()>budget_)
        return {true,false,"original output accepted without cache admission"};
    for (auto entry=entries_.begin();entry!=entries_.end();) {
        if (entry->key==pending.key) { auto old=entry++; erase(old,false); } else ++entry;
    }
    // Evict before addition: account arithmetic cannot overflow.
    while (!entries_.empty() && (resident_>budget_-rendered->residentBytes() || entries_.size()>=limit_))
        erase(std::prev(entries_.end()),true);
    const auto admittedBytes=rendered->residentBytes();
    resident_+=admittedBytes; entries_.push_front({std::move(pending.key),std::move(rendered),std::move(pending.dependencies),admittedBytes});
    ++counts_.stores; trim(); return {true,true,"original output admitted"};
}
void Engine::abandon(Ticket ticket) {
    checkThread(); if (ticket.owner==owner_) pending_.erase(ticket.serial);
}
Statistics Engine::statistics() const {
    checkThread(); auto result=counts_; result.residentBytes=resident_; result.entries=entries_.size(); result.pending=pending_.size(); return result;
}
} // namespace hallow::reuse
