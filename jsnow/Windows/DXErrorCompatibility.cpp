#include <windows.h>
#include <dxgi.h>
#include <cwchar>

extern "C" const WCHAR *WINAPI DXGetErrorStringW(HRESULT error) {
    switch(error) {
    case S_OK:return L"S_OK";
    case S_FALSE:return L"S_FALSE";
    case E_FAIL:return L"E_FAIL";
    case E_INVALIDARG:return L"E_INVALIDARG";
    case E_OUTOFMEMORY:return L"E_OUTOFMEMORY";
    case DXGI_ERROR_DEVICE_REMOVED:return L"DXGI_ERROR_DEVICE_REMOVED";
    case DXGI_ERROR_DEVICE_RESET:return L"DXGI_ERROR_DEVICE_RESET";
    default:return L"HRESULT";
    }
}
extern "C" void WINAPI DXGetErrorDescriptionW(HRESULT error,WCHAR *description,size_t count) {
    if(!description || !count)return;
    description[0]=0;
    if(count>MAXDWORD)return;
    if(!FormatMessageW(FORMAT_MESSAGE_FROM_SYSTEM|FORMAT_MESSAGE_IGNORE_INSERTS,nullptr,(DWORD)error,0,description,(DWORD)count,nullptr))
        _snwprintf(description,count,L"HRESULT 0x%08lX",(unsigned long)(DWORD)error);
    description[count-1]=0;
}
