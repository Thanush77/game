// SALTLINE carmesh.py: edge collapse with quadrics (the corners stay within a fraction of a millimetre of the surface; no face turns over). g++ -O3 -shared -fPIC
#include <vector>
#include <queue>
#include <cmath>
#include <algorithm>
#include <cstdint>
#include <unordered_map>
using namespace std; typedef double D;
struct Q{D a[10]={0};void add(D x,D y,D z,D d,D w){D v[4]={x,y,z,d};int k=0;for(int i=0;i<4;i++)for(int j=i;j<4;j++)a[k++]+=w*v[i]*v[j];}void add(const Q&o){for(int i=0;i<10;i++)a[i]+=o.a[i];}
 D at(const D*p)const{D x=p[0],y=p[1],z=p[2];return a[0]*x*x+2*a[1]*x*y+2*a[2]*x*z+2*a[3]*x+a[4]*y*y+2*a[5]*y*z+2*a[6]*y+a[7]*z*z+2*a[8]*z+a[9];}
 bool best(D*p)const{D A=a[0],B=a[1],C=a[2],E=a[4],F=a[5],G=a[7],r0=-a[3],r1=-a[6],r2=-a[8];D c0=E*G-F*F,c1=C*F-B*G,c2=B*F-C*E,det=A*c0+B*c1+C*c2;D tr=A+E+G;if(fabs(det)<1e-4*tr*tr*tr)return false;D i=1/det;p[0]=i*(c0*r0+c1*r1+c2*r2);p[1]=i*(c1*r0+(A*G-C*C)*r1+(B*C-A*F)*r2);p[2]=i*(c2*r0+(B*C-A*F)*r1+(A*E-B*B)*r2);return true;}};
struct H{D c;int a,b,va,vb;D p[3];bool operator<(const H&o)const{return c>o.c;}};
extern "C" int qem(double*V,int nv,int32_t*F,int nf,int target,double most,double*worst){
 vector<Q> q(nv);vector<vector<int>> vf(nv);vector<char> dead(nf,0);vector<int> ver(nv,0);int live=nf;
 auto nrm=[&](int t,D*n){const D*a=V+3*F[3*t],*b=V+3*F[3*t+1],*c=V+3*F[3*t+2];D u[3],w[3];for(int i=0;i<3;i++){u[i]=b[i]-a[i];w[i]=c[i]-a[i];}n[0]=u[1]*w[2]-u[2]*w[1];n[1]=u[2]*w[0]-u[0]*w[2];n[2]=u[0]*w[1]-u[1]*w[0];D l=sqrt(n[0]*n[0]+n[1]*n[1]+n[2]*n[2]);if(l>1e-15)for(int i=0;i<3;i++)n[i]/=l;return l/2;};
 unordered_map<uint64_t,int> ec;auto key=[](int a,int b){if(a>b)swap(a,b);return((uint64_t)a<<32)|(uint32_t)b;};
 for(int t=0;t<nf;t++){D n[3];D A=nrm(t,n);const D*a=V+3*F[3*t];D d=-(n[0]*a[0]+n[1]*a[1]+n[2]*a[2]);for(int k=0;k<3;k++){q[F[3*t+k]].add(n[0],n[1],n[2],d,A);vf[F[3*t+k]].push_back(t);ec[key(F[3*t+k],F[3*t+(k+1)%3])]++;}}
 for(int t=0;t<nf;t++){D n[3];nrm(t,n);for(int k=0;k<3;k++){int i=F[3*t+k],j=F[3*t+(k+1)%3];if(ec[key(i,j)]!=1)continue;D e[3];for(int m=0;m<3;m++)e[m]=V[3*j+m]-V[3*i+m];D L=e[0]*e[0]+e[1]*e[1]+e[2]*e[2];D g[3]={e[1]*n[2]-e[2]*n[1],e[2]*n[0]-e[0]*n[2],e[0]*n[1]-e[1]*n[0]};D l=sqrt(g[0]*g[0]+g[1]*g[1]+g[2]*g[2])+1e-15;for(int m=0;m<3;m++)g[m]/=l;D d=-(g[0]*V[3*i]+g[1]*V[3*i+1]+g[2]*V[3*i+2]);q[i].add(g[0],g[1],g[2],d,L*60);q[j].add(g[0],g[1],g[2],d,L*60);}}
 priority_queue<H> h;auto push=[&](int a,int b){Q s=q[a];s.add(q[b]);H e;e.a=a;e.b=b;e.va=ver[a];e.vb=ver[b];e.c=1e30;D len=0;for(int m=0;m<3;m++)len+=pow(V[3*a+m]-V[3*b+m],2);
  D c[4][3];int n=3;for(int m=0;m<3;m++){c[0][m]=V[3*a+m];c[1][m]=V[3*b+m];c[2][m]=(c[0][m]+c[1][m])/2;}if(s.best(c[3])){D r=0;for(int m=0;m<3;m++)r+=pow(c[3][m]-c[2][m],2);if(r<len)n=4;}
  for(int i=0;i<n;i++){D v=max(0.0,s.at(c[i]));if(v<e.c){e.c=v;for(int m=0;m<3;m++)e.p[m]=c[i][m];}}e.c+=1e-10*len;h.push(e);};
 for(auto&k:ec)push(k.first>>32,(int)(k.first&0xffffffff));
 *worst=0;while(live>target&&!h.empty()){H e=h.top();h.pop();if(ver[e.a]!=e.va||ver[e.b]!=e.vb)continue;if(e.c>most)break;
  // would a face turn over?
  bool bad=false;int shared=0;vector<int> na,nb;for(int s=0;s<2&&!bad;s++){int v=s?e.b:e.a,o=s?e.a:e.b;for(int t:vf[v]){if(dead[t])continue;int*f=F+3*t;bool has=f[0]==o||f[1]==o||f[2]==o;for(int k=0;k<3;k++)if(f[k]!=v&&f[k]!=o)(s?nb:na).push_back(f[k]);if(has){if(!s)shared++;continue;}D n0[3],n1[3];nrm(t,n0);D sv[3]={V[3*v],V[3*v+1],V[3*v+2]};for(int m=0;m<3;m++)V[3*v+m]=e.p[m];D A=nrm(t,n1);
     D el=0;for(int k=0;k<3;k++){D l=0;for(int m=0;m<3;m++)l+=pow(V[3*f[k]+m]-V[3*f[(k+1)%3]+m],2);el=max(el,l);}
     for(int m=0;m<3;m++)V[3*v+m]=sv[m];if(n0[0]*n1[0]+n0[1]*n1[1]+n0[2]*n1[2]<0.5||A<1e-3*el){bad=true;break;}}}
  if(!bad){sort(na.begin(),na.end());na.erase(unique(na.begin(),na.end()),na.end());sort(nb.begin(),nb.end());nb.erase(unique(nb.begin(),nb.end()),nb.end());vector<int> c;set_intersection(na.begin(),na.end(),nb.begin(),nb.end(),back_inserter(c));if((int)c.size()>max(shared,0))bad=true;}
  if(bad)continue;
  for(int m=0;m<3;m++)V[3*e.a+m]=e.p[m];q[e.a].add(q[e.b]);for(int t:vf[e.b]){if(dead[t])continue;int*f=F+3*t;for(int k=0;k<3;k++)if(f[k]==e.b)f[k]=e.a;if(f[0]==f[1]||f[1]==f[2]||f[0]==f[2]){dead[t]=1;live--;}else vf[e.a].push_back(t);}
  vf[e.b].clear();ver[e.b]++;ver[e.a]++;vector<int>&l=vf[e.a];l.erase(remove_if(l.begin(),l.end(),[&](int t){return dead[t];}),l.end());sort(l.begin(),l.end());l.erase(unique(l.begin(),l.end()),l.end());vector<int> r;for(int t:l)for(int k=0;k<3;k++)if(F[3*t+k]!=e.a)r.push_back(F[3*t+k]);sort(r.begin(),r.end());r.erase(unique(r.begin(),r.end()),r.end());for(int o:r)push(e.a,o);*worst=max(*worst,e.c);}
 int n=0;for(int t=0;t<nf;t++)if(!dead[t]){for(int k=0;k<3;k++)F[3*n+k]=F[3*t+k];n++;}return n;}
