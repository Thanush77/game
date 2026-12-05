// SPDX-License-Identifier: GPL-3.0-or-later
#include "RenderReuse.h"
#include <algorithm>
#include <atomic>
#include <functional>
#include <iostream>
#include <stdexcept>
#include <thread>

using namespace hallow::reuse;
namespace {
void require(bool condition,const char* why) { if (!condition) throw std::runtime_error(why); }
struct Blob:Output {
    std::vector<unsigned char> data;
    explicit Blob(std::size_t n=256,unsigned char value=3):data(n,value) {}
    std::size_t bytes() const noexcept override { return data.size(); }
};
struct Fixture {
    Engine engine;
    Resource source,target;
    View input,output,alias;
    Request request;
    explicit Fixture(std::size_t budget=1024,std::size_t entries=4):engine(budget,entries) {
        source=engine.createResource(256,"source-rgba8-8x8");
        target=engine.createResource(256,"target-rgba8-8x8");
        input=engine.createView(source,"read-whole"); alias=engine.createView(source,"another-mip-view");
        output=engine.createView(target,"write-whole");
        request={"driver/compiler-1","known-pure-shader-1","uniforms/draw/state",{input},output,RequiredProof,0};
    }
    Decision warm() {
        auto decision=engine.prepare(request); require(decision.disposition==Disposition::Miss,"initial miss");
        auto completion=engine.finish(decision.ticket,std::make_shared<Blob>());
        require(completion.accepted && completion.stored,"initial cache admission");
        return engine.prepare(request);
    }
};
std::size_t tests=0;
void test(const char* name,const std::function<void()>& run) {
    run(); ++tests; std::cerr<<"PASS "<<name<<'\n';
}
}
int main() {
    try {
        test("positive hit and immutable output",[]{ Fixture f; auto d=f.warm();
            require(d.disposition==Disposition::Hit,"expected actual hit");
            require(std::dynamic_pointer_cast<const Blob>(d.output)->data[0]==3,"cached bytes");
            require(f.engine.finish(d.ticket).accepted,"restore completion"); });
        test("alias and partial writes invalidate whole backing",[]{ Fixture f; f.engine.abandon(f.warm().ticket);
            f.engine.write(f.alias); require(f.engine.prepare(f.request).disposition==Disposition::Miss,"alias invalidation"); });
        test("unrelated resource write retains safe output",[]{ Fixture f; f.engine.abandon(f.warm().ticket);
            auto r=f.engine.createResource(8,"unrelated"); f.engine.write(f.engine.createView(r,"write"));
            require(f.engine.prepare(f.request).disposition==Disposition::Hit,"unrelated write"); });
        test("input output backing alias bypasses",[]{ Fixture f; f.request.destination=f.alias;
            require(f.engine.prepare(f.request).disposition==Disposition::Bypass,"alias hazard"); });
        test("all missing proof bits and extra bits bypass",[]{ for (unsigned bit=1;bit<=8;bit*=2) {
            Fixture f; f.request.proof=RequiredProof^bit; require(f.engine.prepare(f.request).disposition==Disposition::Bypass,"missing proof"); }
            Fixture f; f.request.proof=RequiredProof|16; require(f.engine.prepare(f.request).disposition==Disposition::Bypass,"unknown proof"); });
        test("queries predication UAV atomics depth blend streamout initial-target unknown bypass",[]{
            for (unsigned effect=1;effect<=Unknown;effect*=2) { Fixture f; f.request.effects=effect;
                require(f.engine.prepare(f.request).disposition==Disposition::Bypass,"effect bypass"); } });
        test("driver shader arguments and view-format changes miss",[]{
            for (int kind=0;kind<4;++kind) { Fixture f; f.engine.abandon(f.warm().ticket);
                if (kind==0) f.request.implementation+="new";
                if (kind==1) f.request.pipeline+="new";
                if (kind==2) f.request.arguments+="new";
                if (kind==3) f.request.inputs={f.alias};
                require(f.engine.prepare(f.request).disposition==Disposition::Miss,"identity invalidation"); } });
        test("length-prefix and embedded-zero keys distinguish fields",[]{ Fixture f;
            f.request.implementation=std::string("a\0b",3);f.request.pipeline="c";f.engine.abandon(f.warm().ticket);
            f.request.implementation="a";f.request.pipeline=std::string("\0bc",3);
            require(f.engine.prepare(f.request).disposition==Disposition::Miss,"binary key ambiguity"); });
        test("write during miss rejects completion and consumes ticket",[]{ Fixture f; auto d=f.engine.prepare(f.request);
            f.engine.write(f.alias); require(!f.engine.finish(d.ticket,std::make_shared<Blob>()).accepted,"stale input accepted");
            require(!f.engine.finish(d.ticket,std::make_shared<Blob>()).accepted,"ticket replay"); });
        test("destination changed during execution rejects completion",[]{ Fixture f; auto d=f.engine.prepare(f.request);
            f.engine.write(f.output); require(!f.engine.finish(d.ticket,std::make_shared<Blob>()).accepted,"stale destination"); });
        test("write during hit rejects completion",[]{ Fixture f; auto d=f.warm(); f.engine.write(f.alias);
            require(!f.engine.finish(d.ticket).accepted,"stale hit restore"); });
        test("unknown write clears resident cache and pending validity",[]{ Fixture f; auto d=f.warm();
            f.engine.unknownWrite(); require(f.engine.statistics().residentBytes==0,"unknown invalidation");
            require(!f.engine.finish(d.ticket).accepted,"unknown completion");
            require(f.engine.prepare(f.request).disposition==Disposition::Miss,"unknown write hit"); });
        test("resource destruction and new identities",[]{ Fixture f; auto d=f.warm(); f.engine.destroy(f.source);
            require(!f.engine.finish(d.ticket).accepted,"destroyed input");
            auto r=f.engine.createResource(256,"source-rgba8-8x8"); require(r!=f.source,"reused identity");
            f.request.inputs={f.engine.createView(r,"read-whole")};
            require(f.engine.prepare(f.request).disposition==Disposition::Miss,"new backing hit"); });
        test("device reset invalidates resources and tickets",[]{ Fixture f; auto d=f.warm(); f.engine.reset();
            require(!f.engine.finish(d.ticket).accepted,"reset ticket");
            require(f.engine.prepare(f.request).disposition==Disposition::Bypass,"reset stale views"); });
        test("foreign engine ticket cannot commit",[]{ Fixture a,b;auto x=a.engine.prepare(a.request),y=b.engine.prepare(b.request);
            require(!b.engine.finish(x.ticket,std::make_shared<Blob>()).accepted,"foreign token");
            require(b.engine.finish(y.ticket,std::make_shared<Blob>()).accepted,"own token"); });
        test("hit artifact replacement refused",[]{ Fixture f;auto d=f.warm();
            require(!f.engine.finish(d.ticket,std::make_shared<Blob>(256,99)).accepted,"hit replacement"); });
        test("wrong-size and over-budget artifacts not admitted",[]{
            for (int kind=0;kind<2;++kind) { Fixture f(kind?128:1024);auto d=f.engine.prepare(f.request);
                auto c=f.engine.finish(d.ticket,std::make_shared<Blob>(kind?256:255));
                require(c.accepted && !c.stored,"cache artifact bounds");
                require(f.engine.statistics().residentBytes==0,"bad artifact stored"); } });
        test("physical allocation padding and unknown allocation refuse admission",[]{
            struct Padded final:Blob {
                const std::size_t cost;
                explicit Padded(std::size_t value):cost(value) {}
                std::size_t residentBytes() const noexcept override { return cost; }
            };
            for (const auto cost:{std::size_t(0),std::size_t(2048)}) {
                Fixture f;auto d=f.engine.prepare(f.request);auto c=f.engine.finish(d.ticket,std::make_shared<Padded>(cost));
                require(c.accepted && !c.stored && f.engine.statistics().residentBytes==0,"allocation cost bounds");
            }
            Fixture f;auto d=f.engine.prepare(f.request);auto c=f.engine.finish(d.ticket,std::make_shared<Padded>(512));
            require(c.stored && f.engine.statistics().residentBytes==512,"padded allocation not charged");
        });
        test("byte budget and LRU eviction",[]{ Fixture f(512,2);
            for (int i=0;i<3;++i) { f.request.arguments=std::to_string(i);auto d=f.engine.prepare(f.request);
                require(f.engine.finish(d.ticket,std::make_shared<Blob>()).stored,"LRU admission"); }
            require(f.engine.statistics().residentBytes==512 && f.engine.statistics().entries==2,"resident cap");
            f.request.arguments="0";require(f.engine.prepare(f.request).disposition==Disposition::Miss,"oldest not evicted");
            f.request.arguments="2";require(f.engine.prepare(f.request).disposition==Disposition::Hit,"recent evicted"); });
        test("pending work bounded and abandon releases capacity",[]{ Fixture f;std::vector<Ticket> tickets;
            for (int i=0;i<8;++i) tickets.push_back(f.engine.prepare(f.request).ticket);
            require(f.engine.prepare(f.request).disposition==Disposition::Bypass,"pending overflow");
            f.engine.abandon(tickets[0]);require(f.engine.prepare(f.request).disposition==Disposition::Miss,"abandon did not release"); });
        test("signature and input expansion bounds",[]{ Fixture f;f.request.arguments=std::string(65536,'x');
            require(f.engine.prepare(f.request).disposition==Disposition::Bypass,"signature overflow");
            Fixture g;g.request.inputs.assign(129,g.input);
            require(g.engine.prepare(g.request).disposition==Disposition::Bypass,"input overflow");
            Fixture h;auto v=h.engine.createView(h.source,std::string(4096,'z'));h.request.inputs.assign(128,v);
            require(h.engine.prepare(h.request).disposition==Disposition::Bypass,"expanded key overflow"); });
        test("owner thread enforced",[]{ Fixture f;std::atomic<bool> rejected{false};std::thread t([&]{
            try { (void)f.engine.statistics(); } catch (const std::logic_error&) { rejected=true; } });t.join();
            require(rejected.load(),"thread ownership not enforced"); });
        test("downstream input invalidated after upstream restore",[]{ Fixture f;
            f.engine.abandon(f.warm().ticket);
            const auto downstream=f.engine.createResource(256,"final");const auto dst=f.engine.createView(downstream,"write");
            Request r=f.request;r.inputs={f.output};r.destination=dst;auto p=f.engine.prepare(r);
            require(f.engine.finish(p.ticket,std::make_shared<Blob>()).stored,"downstream prime");
            auto d=f.engine.prepare(f.request);require(d.disposition==Disposition::Hit,"upstream hit");
            require(f.engine.finish(d.ticket).accepted,"upstream restore");
            require(f.engine.prepare(r).disposition==Disposition::Miss,"downstream stale result"); });

        std::uint64_t comparedBytes=0,hits=0,misses=0,bypasses=0;
        test("2500-step independent differential mutation sequence",[&]{ Fixture f;std::vector<unsigned char> input(256,7);
            std::uint32_t random=0x17a9d3e5;unsigned constant=4;
            for (unsigned step=0;step<2500;++step) {
                random^=random<<13;random^=random>>17;random^=random<<5;
                if (random%13==0) { const auto index=random%input.size();input[index]^=static_cast<unsigned char>(random>>16);f.engine.write(f.alias); }
                if (random%19==0) constant=(constant+1)%17;
                if (random%97==0) f.engine.unknownWrite();
                f.request.arguments=std::string(1,static_cast<char>(constant));
                f.request.effects=random%23==0?Query:0;
                auto d=f.engine.prepare(f.request);
                auto expected=std::make_shared<Blob>();
                for (std::size_t i=0;i<input.size();++i)
                    expected->data[i]=static_cast<unsigned char>((input[i]+constant*3)^(i*7));
                std::shared_ptr<const Blob> actual;
                if (d.disposition==Disposition::Hit) { ++hits;actual=std::dynamic_pointer_cast<const Blob>(d.output); }
                else { actual=expected; if (d.disposition==Disposition::Miss) ++misses;else ++bypasses; }
                require(actual && actual->data==expected->data,"differential output mismatch");comparedBytes+=input.size();
                if (d.disposition==Disposition::Bypass) f.engine.write(f.output);
                else require(f.engine.finish(d.ticket,d.disposition==Disposition::Miss?expected:nullptr).accepted,"valid completion rejected");
                require(f.engine.statistics().residentBytes<=1024 && f.engine.statistics().pending==0,"state bound");
            }
            require(hits>0 && misses>0 && bypasses>0,"differential path coverage");
        });
        std::cout<<"{\"status\":\"PASS_CORE_CONTROLS_ONLY\",\"tests\":"<<tests
            <<",\"mutationSteps\":2500,\"comparedBytes\":"<<comparedBytes
            <<",\"hits\":"<<hits<<",\"misses\":"<<misses<<",\"bypasses\":"<<bypasses
            <<",\"pixelMismatches\":0,\"telegramExecution\":false,\"gameplayQualified\":false}\n";
    } catch (const std::exception& e) { std::cerr<<"FAIL "<<e.what()<<'\n';return 1; }
}
