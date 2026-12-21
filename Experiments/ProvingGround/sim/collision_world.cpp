// SPDX-License-Identifier: GPL-3.0-or-later
#include "collision_world.h"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <functional>
#include <limits>
#include <new>
#include <utility>

namespace jsnowcollision {
namespace {
Vec3 operator+(Vec3 a,Vec3 b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
Vec3 operator-(Vec3 a,Vec3 b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
Vec3 operator*(Vec3 a,double s){return {a.x*s,a.y*s,a.z*s};}
double dot(Vec3 a,Vec3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}
Vec3 cross(Vec3 a,Vec3 b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
Vec3 unit(Vec3 v){const double d=std::sqrt(dot(v,v));return d>0?v*(1/d):Vec3{};}
double component(Vec3 v,int k){return k==0?v.x:k==1?v.y:v.z;}
Vec3 minimum(Vec3 a,Vec3 b){return {std::min(a.x,b.x),std::min(a.y,b.y),std::min(a.z,b.z)};}
Vec3 maximum(Vec3 a,Vec3 b){return {std::max(a.x,b.x),std::max(a.y,b.y),std::max(a.z,b.z)};}
bool finite(double x){return std::isfinite(x)&&std::abs(x)<=1e12;}
bool finite(Vec3 v){return finite(v.x)&&finite(v.y)&&finite(v.z);}
bool contains(Vec3 lo,Vec3 hi,Vec3 p){return p.x>=lo.x&&p.y>=lo.y&&p.z>=lo.z&&p.x<=hi.x&&p.y<=hi.y&&p.z<=hi.z;}
uint32_t u32(const uint8_t *p){return uint32_t(p[0])|(uint32_t(p[1])<<8)|(uint32_t(p[2])<<16)|(uint32_t(p[3])<<24);}
double f32(const uint8_t *p){uint32_t b=u32(p);float f;std::memcpy(&f,&b,4);return f;}
Vec3 vec(const uint8_t *p){return {f32(p),f32(p+4),f32(p+8)};}
bool boxRay(Vec3 lo,Vec3 hi,Vec3 o,Vec3 d,double maxT){
    double first=0,last=maxT;
    for(int k=0;k<3;++k){double p=component(o,k),v=component(d,k);
        if(v==0){if(p<component(lo,k)||p>component(hi,k))return false;continue;}
        double a=(component(lo,k)-p)/v,b=(component(hi,k)-p)/v;
        if(a>b)std::swap(a,b);first=std::max(first,a);last=std::min(last,b);
        if(first>last)return false;
    }return true;
}

// The swept query uses exact face/edge/vertex geometry, not just an expanded
// AABB (which incorrectly fills the rounded corners of a sphere sweep).
Vec3 closestSegment(Vec3 p,Vec3 a,Vec3 b){
    const Vec3 e=b-a;const double ee=dot(e,e);
    return a+e*(ee>0?std::clamp(dot(p-a,e)/ee,0.,1.):0.);
}
bool inTriangle(Vec3 p,Vec3 a,Vec3 b,Vec3 c,Vec3 normal){
    return dot(cross(b-a,p-a),normal)>=0&&dot(cross(c-b,p-b),normal)>=0
        &&dot(cross(a-c,p-c),normal)>=0;
}
Vec3 closestTriangle(Vec3 p,Vec3 a,Vec3 b,Vec3 c){
    const Vec3 n=unit(cross(b-a,c-a));
    if(dot(n,n)>0){const Vec3 projected=p-n*dot(p-a,n);
        if(inTriangle(projected,a,b,c,n))return projected;}
    Vec3 best=closestSegment(p,a,b);double distance=dot(p-best,p-best);
    for(Vec3 q:{closestSegment(p,b,c),closestSegment(p,c,a)}){
        const double value=dot(p-q,p-q);if(value<distance){best=q;distance=value;}}
    return best;
}
Vec3 fallbackNormal(Vec3 d){const Vec3 n=unit(d*(-1));return dot(n,n)>0?n:Vec3{1,0,0};}
bool contact(double t,Vec3 n,Vec3 d,double &best,Vec3 &normal){
    if(!std::isfinite(t)||t<0||t>best)return false;
    best=t;normal=unit(n);if(dot(normal,normal)==0)normal=fallbackNormal(d);return true;
}
long double wideDot(Vec3 a,Vec3 b){
    return static_cast<long double>(a.x)*b.x+static_cast<long double>(a.y)*b.y
        +static_cast<long double>(a.z)*b.z;
}
// The discriminant is computed from the closest line point, avoiding b*b-a*c
// cancellation on long paths. Stable product-of-roots then avoids cancellation
// at a near entry. This does not rely on long double being wider on ARM64.
template<class Take> void quadratic(Vec3 offset,Vec3 travel,double radius,Take take){
    const long double a=wideDot(travel,travel),b=wideDot(offset,travel),
        r=radius,c=wideDot(offset,offset)-r*r;
    if(a<=0)return;
    const long double t=-b/a,
        x=std::fma(t,static_cast<long double>(travel.x),static_cast<long double>(offset.x)),
        y=std::fma(t,static_cast<long double>(travel.y),static_cast<long double>(offset.y)),
        z=std::fma(t,static_cast<long double>(travel.z),static_cast<long double>(offset.z));
    const long double clearance=r*r-(x*x+y*y+z*z);if(clearance<0)return;
    const long double q=-b-std::copysign(std::sqrt(clearance*a),b);
    if(q==0){take(double(-b/a));return;}
    take(double(q/a));take(double(c/q));
}
bool sphereSweep(Vec3 o,Vec3 d,Vec3 centre,double radius,double &best,Vec3 &normal){
    const Vec3 offset=o-centre;
    const long double c=wideDot(offset,offset)-static_cast<long double>(radius)*radius;
    if(c<=0)return contact(0,offset,d,best,normal);
    bool hit=false;
    quadratic(offset,d,radius,[&](double t){
        if(contact(t,o+d*t-centre,d,best,normal))hit=true;});
    return hit;
}
bool capsuleSweep(Vec3 o,Vec3 d,Vec3 a,Vec3 b,double radius,double &best,Vec3 &normal){
    const Vec3 closest=closestSegment(o,a,b),separation=o-closest;
    if(wideDot(separation,separation)<=static_cast<long double>(radius)*radius)
        return contact(0,separation,d,best,normal);
    const Vec3 axis=b-a;const double aa=dot(axis,axis);
    bool hit=false;
    if(aa>0){
        const double pos=dot(o-a,axis)/aa,speed=dot(d,axis)/aa;
        const Vec3 radial=o-a-axis*pos,travel=d-axis*speed;
        quadratic(radial,travel,radius,[&](double t){
                const double along=pos+speed*t;
                if(along>=0&&along<=1&&contact(t,radial+travel*t,d,best,normal))hit=true;});
    }
    if(sphereSweep(o,d,a,radius,best,normal))hit=true;
    if(aa>0&&sphereSweep(o,d,b,radius,best,normal))hit=true;
    return hit;
}
bool triangleSweep(Vec3 o,Vec3 d,Vec3 a,Vec3 b,Vec3 c,double radius,double &best,Vec3 &normal){
    const Vec3 n=unit(cross(b-a,c-a)),closest=closestTriangle(o,a,b,c),q=o-closest;
    if(wideDot(q,q)<=static_cast<long double>(radius)*radius){
        Vec3 direction=q;
        if(dot(direction,direction)==0){direction=n;if(dot(direction,d)>0)direction=direction*(-1);}
        return contact(0,direction,d,best,normal);
    }
    bool hit=false;
    const double speed=dot(d,n),height=dot(o-a,n);
    if(speed!=0){for(double side:{-1.,1.}){
        const double t=(side*radius-height)/speed;
        if(t>=0&&t<=best&&inTriangle(o+d*t-n*(side*radius),a,b,c,n)
                &&contact(t,n*side,d,best,normal))hit=true;}}
    if(capsuleSweep(o,d,a,b,radius,best,normal))hit=true;
    if(capsuleSweep(o,d,b,c,radius,best,normal))hit=true;
    if(capsuleSweep(o,d,c,a,radius,best,normal))hit=true;
    return hit;
}
bool cylinderSweep(Vec3 o,Vec3 d,Vec3 a,Vec3 b,double cylinderRadius,double radius,double &best,Vec3 &normal){
    // Squared distance to a closed convex cylinder is convex along a line.
    // Its derivative is 2*dot(point-projection, travel). Locate the minimum,
    // then bisect the first radius crossing, including the rounded cap rim.
    // This uses the actual finite cylinder, not an enlarged capsule/AABB.
    const double length=std::sqrt(dot(b-a,b-a));const Vec3 axis=(b-a)*(1/length),offset=o-a;
    auto evaluate=[&](double t,Vec3 &separation){
        const Vec3 p{std::fma(t,d.x,offset.x),std::fma(t,d.y,offset.y),std::fma(t,d.z,offset.z)};
        const double along=dot(p,axis);const Vec3 radial=p-axis*along;
        const double rho=std::sqrt(dot(radial,radial)),outward=std::max(rho-cylinderRadius,0.),
            axial=along-std::clamp(along,0.,length);
        separation=axis*axial+(rho>0?radial*(outward/rho):Vec3{});
        return outward*outward+axial*axial;
    };
    Vec3 separation{};const double r2=radius*radius;
    if(evaluate(0,separation)<=r2)return contact(0,separation,d,best,normal);
    if(dot(separation,d)>=0)return false;
    double minimum=1;
    evaluate(1,separation);
    if(dot(separation,d)>0){
        double lo=0,hi=1;
        for(unsigned i=0;i<96;++i){const double mid=lo+(hi-lo)*.5;if(mid==lo||mid==hi)break;
            evaluate(mid,separation);if(dot(separation,d)<0)lo=mid;else hi=mid;}
        minimum=lo+(hi-lo)*.5;
    }
    const double closest=evaluate(minimum,separation);
    if(closest>r2)return false;
    if(closest==r2)return contact(minimum,separation,d,best,normal);
    double lo=0,hi=minimum;
    for(unsigned i=0;i<96;++i){const double mid=lo+(hi-lo)*.5;if(mid==lo||mid==hi)break;
        if(evaluate(mid,separation)>r2)lo=mid;else hi=mid;}
    evaluate(hi,separation);return contact(hi,separation,d,best,normal);
}
}

bool World::load(const void *bytes,size_t size,std::string &error){
    error.clear();
    if(!bytes){error="collision: null payload";return false;}
    World next;
    try {if(!next.parse(static_cast<const uint8_t*>(bytes),size,error))return false;}
    catch(const std::bad_alloc&){error="collision: allocation failed";return false;}
    shapes_.swap(next.shapes_);nodes_.swap(next.nodes_);return true;
}

bool World::parse(const uint8_t *b,size_t size,std::string &error){
    auto fail=[&](const char *why){error=why;return false;};
    if(size<24||std::memcmp(b,"JSCL0001",8))return fail("collision: header");
    uint32_t ns=u32(b+8),nn=u32(b+12);
    if(!ns||ns>1000000||!nn||nn>ns*2-1||u32(b+16)||u32(b+20))return fail("collision: counts/profile");
    if(size!=24+size_t(ns)*80+size_t(nn)*40)return fail("collision: payload extent");
    shapes_.reserve(ns);nodes_.reserve(nn);std::vector<uint8_t> ids(ns,0);
    for(uint32_t i=0;i<ns;++i){const uint8_t *p=b+24+size_t(i)*80;
        Shape s{};s.kind=u32(p);s.id=u32(p+4);s.node=u32(p+8);s.polygon=u32(p+12);
        if(s.kind>4||s.id>=ns||ids[s.id]++||s.node>=4096||s.polygon>=1000000)return fail("collision: shape identity/type");
        for(int k=0;k<4;++k){s.p[k]=vec(p+16+k*12);if(!finite(s.p[k]))return fail("collision: shape coordinate");}
        s.radius=f32(p+64);s.margin=f32(p+68);
        if(!finite(s.radius)||s.radius<0||!finite(s.margin)||s.margin<0||u32(p+72)||u32(p+76))return fail("collision: radius/margin/profile");
        if((s.kind==0||s.kind==3)&&s.radius!=0)return fail("collision: nonradial shape radius");
        if(s.kind==3){double det=dot(s.p[1],cross(s.p[2],s.p[3]));
            double scale=std::sqrt(dot(s.p[1],s.p[1])*dot(s.p[2],s.p[2])*dot(s.p[3],s.p[3]));
            if(!scale||std::abs(det)<1e-10*scale)return fail("collision: singular box");}
        if(s.kind==4&&dot(s.p[1]-s.p[0],s.p[1]-s.p[0])<=1e-24)return fail("collision: degenerate cylinder");
        shapes_.push_back(s);
    }
    const uint8_t *nb=b+24+size_t(ns)*80;
    for(uint32_t i=0;i<nn;++i){const uint8_t *p=nb+size_t(i)*40;
        Node n{vec(p),vec(p+12),u32(p+24),u32(p+28),u32(p+32)};
        if(!finite(n.lo)||!finite(n.hi)||!contains(n.lo,n.hi,n.lo)||!contains(n.lo,n.hi,n.hi)
                ||n.end<=i||n.end>nn||u32(p+36))return fail("collision: node bounds/escape");
        nodes_.push_back(n);
    }
    uint32_t nextShape=0;
    std::function<bool(uint32_t,unsigned)> verify=[&](uint32_t i,unsigned depth){
        if(i>=nn||depth>32)return false;const Node&n=nodes_[i];
        if(n.count){
            if(n.count>8||n.end!=i+1||n.first!=nextShape||n.first>ns||n.count>ns-n.first)return false;
            for(uint32_t k=n.first;k<n.first+n.count;++k){Vec3 lo,hi;bounds(shapes_[k],lo,hi);
                if(!contains(n.lo,n.hi,lo)||!contains(n.lo,n.hi,hi))return false;}
            nextShape+=n.count;return true;
        }
        if(n.first||i+1>=n.end)return false;
        uint32_t left=i+1,right=nodes_[left].end;
        if(right>=n.end||nodes_[right].end!=n.end)return false;
        for(uint32_t child:{left,right})if(!contains(n.lo,n.hi,nodes_[child].lo)||!contains(n.lo,n.hi,nodes_[child].hi))return false;
        return verify(left,depth+1)&&verify(right,depth+1);
    };
    if(nodes_[0].end!=nn||!verify(0,0)||nextShape!=ns)return fail("collision: tree topology/coverage");
    return true;
}

void World::bounds(const Shape&s,Vec3&lo,Vec3&hi){
    lo=hi=s.p[0];
    if(s.kind==3){for(int mask=0;mask<8;++mask){Vec3 p=s.p[0];
        for(int j=0;j<3;++j)if(mask&(1<<j))p=p+s.p[j+1];lo=minimum(lo,p);hi=maximum(hi,p);}}
    else {const int count=s.kind==0?3:(s.kind==2||s.kind==4)?2:1;
        for(int j=1;j<count;++j){lo=minimum(lo,s.p[j]);hi=maximum(hi,s.p[j]);}
        if(s.kind!=0){const Vec3 r{s.radius,s.radius,s.radius};lo=lo-r;hi=hi+r;}}
}

bool World::sweep(const Shape&s,Vec3 o,Vec3 d,double radius,double &best,Vec3 &normal){
    if(s.kind==0)return triangleSweep(o,d,s.p[0],s.p[1],s.p[2],radius,best,normal);
    if(s.kind==1)return sphereSweep(o,d,s.p[0],radius+s.radius,best,normal);
    if(s.kind==2)return capsuleSweep(o,d,s.p[0],s.p[1],radius+s.radius,best,normal);
    if(s.kind==4)return cylinderSweep(o,d,s.p[0],s.p[1],s.radius,radius,best,normal);
    if(s.kind!=3)return false; // load rejects all unknown primitive kinds
    const Vec3 rows[3]={cross(s.p[2],s.p[3]),cross(s.p[3],s.p[1]),cross(s.p[1],s.p[2])};
    const double det=dot(s.p[1],rows[0]);bool inside=true;
    for(Vec3 row:rows){const double t=dot(o-s.p[0],row)/det;inside=inside&&t>=0&&t<=1;}
    if(inside)return contact(0,fallbackNormal(d),d,best,normal);
    bool hit=false;
    // A closed parallelepiped, including skew/mirrored bases: six actual faces.
    for(int axis=0;axis<3;++axis)for(int side=0;side<2;++side){
        const Vec3 a=s.p[0]+s.p[axis+1]*side,u=s.p[(axis+1)%3+1],v=s.p[(axis+2)%3+1];
        if(triangleSweep(o,d,a,a+u,a+u+v,radius,best,normal))hit=true;
        if(triangleSweep(o,d,a,a+u+v,a+v,radius,best,normal))hit=true;
    }
    return hit;
}

bool World::intersect(const Shape&s,Vec3 o,Vec3 d,double &best,Vec3 &normal){
    bool hit=false;
    auto take=[&](double t,Vec3 n){if(t>=0&&t<=best&&std::isfinite(t)){
        best=t;normal=unit(n);if(dot(normal,d)>0)normal=normal*(-1);hit=true;}};
    auto sphere=[&](Vec3 c,double r){
        Vec3 q=o-c;double a=dot(d,d),b=dot(q,d),cc=dot(q,q)-r*r;
        if(cc<=0){take(0,d*(-1));return;}
        double disc=b*b-a*cc;if(disc<0)return;
        double t=(-b-std::sqrt(disc))/a;take(t,o+d*t-c);
    };
    if(s.kind==0){
        Vec3 e1=s.p[1]-s.p[0],e2=s.p[2]-s.p[0],p=cross(d,e2);
        double det=dot(e1,p);if(det==0)return false;Vec3 q=o-s.p[0];
        double u=dot(q,p)/det;if(u<0||u>1)return false;Vec3 v=cross(q,e1);
        double w=dot(d,v)/det;if(w<0||u+w>1)return false;
        take(dot(e2,v)/det,cross(e1,e2));
    }else if(s.kind==1)sphere(s.p[0],s.radius);
    else if(s.kind==3){
        Vec3 rows[3]={cross(s.p[2],s.p[3]),cross(s.p[3],s.p[1]),cross(s.p[1],s.p[2])};
        double det=dot(s.p[1],rows[0]);for(auto &r:rows)r=r*(1/det);
        Vec3 offset=o-s.p[0];double first=0,last=best;Vec3 n=d*(-1);
        for(int k=0;k<3;++k){double p=dot(offset,rows[k]),v=dot(d,rows[k]);
            if(v==0){if(p<0||p>1)return false;continue;}
            double a=-p/v,b=(1-p)/v;Vec3 entering=rows[k]*(-1);
            if(a>b){std::swap(a,b);entering=rows[k];}
            if(a>first){first=a;n=entering;}last=std::min(last,b);if(first>last)return false;
        }take(first,n);
    }else{
        Vec3 axis=s.p[1]-s.p[0],q=o-s.p[0];double aa=dot(axis,axis);
        if(aa==0){sphere(s.p[0],s.radius);return hit;} // capsule degenerates to a sphere
        double pos=dot(q,axis)/aa,speed=dot(d,axis)/aa;
        Vec3 radial=q-axis*pos,travel=d-axis*speed;
        double r2=s.radius*s.radius;
        if(s.kind==2){Vec3 closest=s.p[0]+axis*std::clamp(pos,0.,1.);
            if(dot(o-closest,o-closest)<=r2){take(0,d*(-1));return hit;}}
        else if(pos>=0&&pos<=1&&dot(radial,radial)<=r2){take(0,d*(-1));return hit;}
        double a=dot(travel,travel),b=2*dot(radial,travel),c=dot(radial,radial)-r2;
        double disc=b*b-4*a*c;
        if(a>0&&disc>=0){double root=std::sqrt(disc);
            for(double t:{(-b-root)/(2*a),(-b+root)/(2*a)}){double along=pos+speed*t;
                if(along>=0&&along<=1)take(t,radial+travel*t);}}
        if(s.kind==2){sphere(s.p[0],s.radius);sphere(s.p[1],s.radius);}
        else if(speed!=0){for(double end:{0.,1.}){double t=(end-pos)/speed;Vec3 radialHit=radial+travel*t;
            if(dot(radialHit,radialHit)<=r2)take(t,axis*(end==0?-1:1));}}
    }
    return hit;
}

bool World::cast(Vec3 from,Vec3 to,Hit &hit,std::string &error,QueryMode mode) const{
    hit=Hit{};error.clear();Vec3 d=to-from;
    if(shapes_.empty()||!finite(from)||!finite(to)||dot(d,d)==0
            ||(mode!=QueryMode::Indexed&&mode!=QueryMode::FullScan)){
        error="collision: invalid segment/world";return false;}
    auto query=[&](const Shape&s){++hit.primitiveTests;double t=hit.fraction;Vec3 n{};
        if(intersect(s,from,d,t,n)&&(!hit.hit||t<hit.fraction||(t==hit.fraction&&s.id<hit.shape))){
            hit.hit=true;hit.fraction=t;hit.normal=n;hit.shape=s.id;hit.kind=s.kind;
            hit.sourceNode=s.node;hit.sourcePolygon=s.polygon;}};
    if(mode==QueryMode::FullScan){for(const auto&s:shapes_)query(s);return true;}
    uint32_t i=0;
    while(i<nodes_.size()){const Node&n=nodes_[i];++hit.nodeVisits;
        if(!boxRay(n.lo,n.hi,from,d,hit.fraction)){i=n.end;continue;}
        if(n.count)for(uint32_t j=n.first;j<n.first+n.count;++j)query(shapes_[j]);
        ++i;
    }return true;
}

bool World::sweepSphere(Vec3 from,Vec3 to,double radius,Hit &hit,std::string &error,QueryMode mode) const{
    hit=Hit{};error.clear();
    if(shapes_.empty()||!finite(from)||!finite(to)||!finite(radius)||radius<1e-6
            ||(mode!=QueryMode::Indexed&&mode!=QueryMode::FullScan)){
        error="collision: invalid sphere sweep/world";return false;}
    const Vec3 d=to-from,expand{radius,radius,radius};
    auto query=[&](const Shape&s){
        Vec3 lo,hi;bounds(s,lo,hi);
        if(!boxRay(lo-expand,hi+expand,from,d,1))return;
        ++hit.primitiveTests;double t=hit.fraction;Vec3 n{};
        if(sweep(s,from,d,radius,t,n)&&(!hit.hit||t<hit.fraction||(t==hit.fraction&&s.id<hit.shape))){
            hit.hit=true;hit.fraction=t;hit.normal=n;hit.shape=s.id;hit.kind=s.kind;
            hit.sourceNode=s.node;hit.sourcePolygon=s.polygon;}
    };
    if(mode==QueryMode::FullScan){for(const auto&s:shapes_)query(s);return true;}
    uint32_t i=0;
    while(i<nodes_.size()){const Node&n=nodes_[i];++hit.nodeVisits;
        if(!boxRay(n.lo-expand,n.hi+expand,from,d,hit.fraction)){i=n.end;continue;}
        if(n.count)for(uint32_t j=n.first;j<n.first+n.count;++j)query(shapes_[j]);
        ++i;
    }
    return true;
}
}
