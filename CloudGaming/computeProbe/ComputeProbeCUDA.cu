// SPDX-License-Identifier: GPL-3.0-or-later
// Authorized NVIDIA-worker graphics probe. No provider provisioning or CPU fallback.
// Prepared on Intel Mac; CUDA compilation/execution must be qualified separately.
#include <cuda_runtime.h>
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
#define HP_INLINE __device__ __forceinline__
#include "ProbeRaster.h"

static void checked(cudaError_t error) {
    if (error!=cudaSuccess) throw std::runtime_error(cudaGetErrorString(error));
}
struct DeviceBuffer {
    HP_Sample *pixels=nullptr;
    explicit DeviceBuffer(size_t count) { checked(cudaMalloc(reinterpret_cast<void **>(&pixels),count*sizeof(HP_Sample))); }
    ~DeviceBuffer() { if(pixels) cudaFree(pixels); }
    DeviceBuffer(const DeviceBuffer &)=delete;
    DeviceBuffer &operator=(const DeviceBuffer &)=delete;
};
__global__ static void raster(HP_Sample *out,int width,int height,int shift,int reverse) {
    int x=static_cast<int>(blockIdx.x*blockDim.x+threadIdx.x);
    int y=static_cast<int>(blockIdx.y*blockDim.y+threadIdx.y);
    if(x<width && y<height) out[y*width+x]=hpPixel(x,y,width,height,shift,reverse);
}
using Clock=std::chrono::steady_clock;
static double milliseconds(Clock::time_point start) {
    return std::chrono::duration<double,std::milli>(Clock::now()-start).count();
}
static double percentile(std::vector<double> values,double p) {
    if(values.empty()) return 0;
    std::sort(values.begin(),values.end());return values[static_cast<size_t>((values.size()-1)*p)];
}
static std::string quoted(const std::string &s) {
    std::ostringstream out;out<<'"';
    const char *hex="0123456789abcdef";
    for(unsigned char c:s) {
        if(c=='"' || c=='\\') out<<'\\'<<c;
        else if(c<32) out<<"\\u00"<<hex[c>>4]<<hex[c&15];
        else out<<c;
    }
    out<<'"';return out.str();
}
int main(int argc,char **argv) {
    try {
        if(argc!=4 && argc!=5) throw std::runtime_error("width640|1280 frames30..900 fresh-folder [--emit-bgra]");
        int width=std::stoi(argv[1]),frames=std::stoi(argv[2]);
        if((width!=640 && width!=1280)||frames<30||frames>900) throw std::runtime_error("Probe bounds");
        int height=width*9/16;
        bool emit=argc==5;
        if(emit && std::string(argv[4])!="--emit-bgra") throw std::runtime_error("Unknown option");
        uint32_t endian=1;if(*reinterpret_cast<unsigned char *>(&endian)!=1) throw std::runtime_error("Requires little endian host");
        int count=0;checked(cudaGetDeviceCount(&count));
        if(count<1) throw std::runtime_error("No CUDA GPU; CPU fallback refused");
        checked(cudaSetDevice(0));cudaDeviceProp prop{};checked(cudaGetDeviceProperties(&prop,0));
        const std::filesystem::path folder(argv[3]);
        if(!std::filesystem::create_directory(folder)) throw std::runtime_error("Output already exists");
        DeviceBuffer device(static_cast<size_t>(width)*height);
        std::vector<HP_Sample> host(static_cast<size_t>(width)*height);
        std::vector<uint32_t> bgra(emit ? host.size() : 0);
        auto draw=[&](int w,int shift,int reverse) {
            int h=w*9/16;
            auto start=Clock::now();
            raster<<<dim3((w+7)/8,(h+7)/8),dim3(8,8)>>>(device.pixels,w,h,shift,reverse);
            checked(cudaGetLastError());checked(cudaDeviceSynchronize());
            double renderMs=milliseconds(start);start=Clock::now();
            checked(cudaMemcpy(host.data(),device.pixels,static_cast<size_t>(w)*h*sizeof(HP_Sample),cudaMemcpyDeviceToHost));
            return std::pair<double,double>(renderMs,milliseconds(start));
        };
        for(int shift:{-16,0,16}) for(int reverse:{0,1}) {
            draw(64,shift,reverse);
            std::ofstream file(folder/("pixels-"+std::to_string(shift)+"-"+std::to_string(reverse)+".raw"),std::ios::binary);
            file.write(reinterpret_cast<const char *>(host.data()),64*36*sizeof(HP_Sample));
            if(!file) throw std::runtime_error("Fixture output failed");
        }
        std::vector<double> render,copy,service;
        const auto start=Clock::now();
        for(int frame=0;frame<frames;frame++) {
            std::this_thread::sleep_until(start+std::chrono::microseconds(static_cast<int64_t>(frame)*1000000/30));
            auto began=Clock::now();
            int shift=((frame/10)%17-8)*width/64;
            auto timing=draw(width,shift,0);
            if(emit) {
                for(size_t n=0;n<host.size();n++) bgra[n]=host[n].bgra;
                std::cout.write(reinterpret_cast<const char *>(bgra.data()),static_cast<std::streamsize>(bgra.size()*4));
                if(!std::cout) throw std::runtime_error("Video consumer closed");
            }
            if(frame>=10) { render.push_back(timing.first);copy.push_back(timing.second);service.push_back(milliseconds(began)); }
        }
        double elapsed=milliseconds(start);
        int driver=0,runtime=0;checked(cudaDriverGetVersion(&driver));checked(cudaRuntimeGetVersion(&runtime));
        std::ofstream report(folder/"cuda.json");
        report<<"{\"status\":\"CUDA_GRAPHICS_RUN_REQUIRES_ORACLE_VALIDATION\",\"gpu\":"<<quoted(prop.name)
              <<",\"cudaDriverVersion\":"<<driver<<",\"cudaRuntimeVersion\":"<<runtime
              <<",\"computeCapability\":"<<quoted(std::to_string(prop.major)+"."+std::to_string(prop.minor))
              <<",\"width\":"<<width<<",\"height\":"<<height<<",\"frames\":"<<frames<<",\"elapsedMs\":"<<elapsed
              <<",\"kernelAndSyncP95Ms\":"<<percentile(render,.95)<<",\"readbackP95Ms\":"<<percentile(copy,.95)
              <<",\"serviceP95Ms\":"<<percentile(service,.95)<<",\"rawBgraEmitted\":"<<(emit?"true":"false")
              <<",\"maxFramesInFlight\":1,\"syntheticControls\":true,\"cpuRendererFallback\":false,\"encodingQualified\":false"
              <<",\"providerIdentityVerified\":false,\"ccModeVerified\":false,\"cocoonExecutionVerified\":false,\"gtaGameplay\":false}\n";
        if(!report) throw std::runtime_error("Report output failed");
        return 0;
    } catch(const std::exception &e) { std::cerr<<"CUDA compute probe failed: "<<e.what()<<'\n';return 1; }
}
