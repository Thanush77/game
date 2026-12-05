#define WIN32_LEAN_AND_MEAN
#define __WINESRC__
#include <windows.h>
#include "ntgdi.h"
#include "ntuser.h"
#include <stddef.h>
_Static_assert(sizeof(GDI_HANDLE_ENTRY)==24,"AMD64 shared GDI handle stride");
_Static_assert(offsetof(GDI_HANDLE_ENTRY,UserPointer)==16,"GDI client pointer field");
_Static_assert(offsetof(GDI_HANDLE_ENTRY,Type)==14,"GDI handle type field");
_Static_assert(sizeof(DC_ATTR)==192,"Pinned Wine DC_ATTR size");
_Static_assert(offsetof(DC_ATTR,vis_rect)==72,"DC visible rectangle");
_Static_assert(offsetof(DC_ATTR,wnd_ext)==108,"DC window extent");
_Static_assert(offsetof(DC_ATTR,print)==184,"DC printer pointer");
_Static_assert(sizeof(BITMAP)==32,"AMD64 bitmap layout");
_Static_assert(sizeof(DIBSECTION)==104,"AMD64 DIB section layout");
_Static_assert(offsetof(DIBSECTION,dsBmih)==32,"DIB header offset");
_Static_assert(offsetof(DIBSECTION,dshSection)==88,"DIB section handle offset");
_Static_assert(sizeof(struct cursoricon_frame)==40,"AMD64 cursor bitmap frame");
_Static_assert(sizeof(struct cursoricon_desc)==48,"AMD64 cursor descriptor");
_Static_assert(offsetof(struct cursoricon_desc,frames)==16,"Cursor frame array pointer");
__declspec(dllexport) volatile DWORD DisplayStage;
__declspec(dllexport) volatile DWORD WindowStyleChecks,WindowStyleError;
__declspec(dllexport) volatile ULONGLONG WindowStyleReturn;
static DWORD style_control,style_changing,style_changed;
static LRESULT WINAPI style_proc(HWND hwnd,UINT message,WPARAM wp,LPARAM lp){
    if(message==WM_NCCREATE)return TRUE;
    if(message==WM_STYLECHANGING){
        STYLESTRUCT *s=(STYLESTRUCT*)lp;style_changing++;
        if(s->styleOld!=(DWORD)GetWindowLongW(hwnd,(int)wp))WindowStyleError=1;
        if(style_control==1&&wp==(WPARAM)GWL_EXSTYLE)s->styleNew|=WS_EX_TOOLWINDOW;
        if(style_control==2){style_control=0;SetWindowLongW(hwnd,GWL_EXSTYLE,WS_EX_NOACTIVATE);}
        if(style_control==3){style_control=0;DestroyWindow(hwnd);}
        return DefWindowProcW(hwnd,message,wp,lp);
    }
    if(message==WM_STYLECHANGED){
        STYLESTRUCT *s=(STYLESTRUCT*)lp;style_changed++;
        if(s->styleNew!=(DWORD)GetWindowLongW(hwnd,(int)wp))WindowStyleError=2;
        s->styleNew=0; /* The changed notification cannot modify stored state. */
        return 0;
    }
    return 0;
}
static DWORD window_style_test(void){
    HINSTANCE instance=GetModuleHandleW(0);WNDCLASSW c={0};HWND w;DWORD old,key,flags;BYTE alpha;LONG_PTR data;unsigned changing,changed;
    c.lpfnWndProc=style_proc;c.hInstance=instance;c.lpszClassName=L"OwnedStyleFixture";
#define STYLE_CHECK(expr) do{WindowStyleChecks++;if(!(expr))return 100+WindowStyleChecks;}while(0)
    STYLE_CHECK(RegisterClassW(&c)!=0);
    w=CreateWindowExW(0,c.lpszClassName,L"Style callbacks",WS_POPUP,0,0,64,64,0,0,instance,0);
    STYLE_CHECK(w!=0);
    STYLE_CHECK(GetWindowLongPtrW(w,GWLP_USERDATA)==0);
    data=(LONG_PTR)0x1234567812345678ULL;
    STYLE_CHECK(SetWindowLongPtrW(w,GWLP_USERDATA,data)==0);
    STYLE_CHECK(GetWindowLongPtrW(w,GWLP_USERDATA)==data&&GetWindowLongPtrA(w,GWLP_USERDATA)==data);
    STYLE_CHECK((DWORD)GetWindowLongA(w,GWLP_USERDATA)==0x12345678);
    STYLE_CHECK((DWORD)SetWindowLongA(w,GWLP_USERDATA,0x87654321)==0x12345678);
    STYLE_CHECK((ULONGLONG)GetWindowLongPtrW(w,GWLP_USERDATA)==0xffffffff87654321ULL);
    style_control=1;changing=style_changing;changed=style_changed;
    STYLE_CHECK(SetWindowLongA(w,GWL_EXSTYLE,WS_EX_LAYERED)==0);
    STYLE_CHECK(style_changing==changing+1&&style_changed==changed+1&&WindowStyleError==0);
    STYLE_CHECK(GetWindowLongW(w,GWL_EXSTYLE)==(WS_EX_LAYERED|WS_EX_TOOLWINDOW));
    style_control=0;
    WindowStyleReturn=SetWindowLongPtrW(w,GWL_EXSTYLE,(LONG_PTR)0x1234567800080080ULL);
    STYLE_CHECK(WindowStyleReturn==(WS_EX_LAYERED|WS_EX_TOOLWINDOW));
    STYLE_CHECK(GetWindowLongA(w,GWL_EXSTYLE)==(WS_EX_LAYERED|WS_EX_TOOLWINDOW));
    key=0x11223344;alpha=99;flags=0x55667788;SetLastError(0);
    STYLE_CHECK(!GetLayeredWindowAttributes(w,&key,&alpha,&flags)&&GetLastError()==ERROR_INVALID_WINDOW_HANDLE);
    STYLE_CHECK(key==0x11223344&&alpha==99&&flags==0x55667788);
    STYLE_CHECK(SetLayeredWindowAttributes(w,0,0,LWA_ALPHA));
    STYLE_CHECK(GetLayeredWindowAttributes(w,&key,&alpha,&flags)&&key==0&&alpha==0&&flags==LWA_ALPHA);
    STYLE_CHECK(GetLayeredWindowAttributes(w,0,0,0));
    STYLE_CHECK(SetLayeredWindowAttributes(w,RGB(1,2,3),127,LWA_ALPHA|LWA_COLORKEY));
    STYLE_CHECK(GetLayeredWindowAttributes(w,&key,&alpha,&flags)&&key==RGB(1,2,3)&&alpha==127&&flags==(LWA_ALPHA|LWA_COLORKEY));
    STYLE_CHECK(SetLayeredWindowAttributes(w,RGB(4,5,6),23,LWA_COLORKEY));
    STYLE_CHECK(GetLayeredWindowAttributes(w,&key,&alpha,&flags)&&key==RGB(4,5,6)&&alpha==127&&flags==LWA_COLORKEY);
    SetLastError(0);STYLE_CHECK(!SetLayeredWindowAttributes(w,0,0,16)&&GetLastError()==ERROR_CALL_NOT_IMPLEMENTED);
    STYLE_CHECK(GetLayeredWindowAttributes(w,&key,&alpha,&flags)&&key==RGB(4,5,6)&&alpha==127&&flags==LWA_COLORKEY);
    key=0x11223344;alpha=99;SetLastError(0);
    STYLE_CHECK(!GetLayeredWindowAttributes(w,&key,&alpha,(DWORD*)0xdeadbeef)&&GetLastError()==ERROR_NOACCESS);
    STYLE_CHECK(key==0x11223344&&alpha==99);
    SetWindowLongW(w,GWL_EXSTYLE,0);SetLastError(0);
    STYLE_CHECK(!GetLayeredWindowAttributes(w,&key,&alpha,&flags)&&GetLastError()==ERROR_INVALID_WINDOW_HANDLE);
    SetLastError(0);STYLE_CHECK(!SetLayeredWindowAttributes(w,0,0,LWA_ALPHA)&&GetLastError()==ERROR_INVALID_WINDOW_HANDLE);
    SetWindowLongW(w,GWL_EXSTYLE,WS_EX_LAYERED|WS_EX_TOOLWINDOW);SetLastError(0);
    STYLE_CHECK(!GetLayeredWindowAttributes(w,&key,&alpha,&flags)&&GetLastError()==ERROR_INVALID_WINDOW_HANDLE);
    STYLE_CHECK(SetLayeredWindowAttributes(w,RGB(7,8,9),255,LWA_COLORKEY));
    STYLE_CHECK(GetLayeredWindowAttributes(w,&key,&alpha,&flags)&&key==RGB(7,8,9)&&alpha==0&&flags==LWA_COLORKEY);
    /* WS_EX_TOPMOST may only change through SetWindowPos. */
    STYLE_CHECK(SetWindowLongW(w,GWL_EXSTYLE,WS_EX_TOPMOST)==(WS_EX_LAYERED|WS_EX_TOOLWINDOW));
    STYLE_CHECK(GetWindowLongW(w,GWL_EXSTYLE)==0);
    style_control=2;changing=style_changing;changed=style_changed;
    STYLE_CHECK(SetWindowLongW(w,GWL_EXSTYLE,WS_EX_TOOLWINDOW)==WS_EX_NOACTIVATE);
    STYLE_CHECK(GetWindowLongW(w,GWL_EXSTYLE)==WS_EX_TOOLWINDOW&&style_changing==changing+2&&style_changed==changed+2);
    old=GetWindowLongW(w,GWL_STYLE);
    STYLE_CHECK((DWORD)SetWindowLongW(w,GWL_STYLE,WS_POPUP|WS_VISIBLE)==old);
    STYLE_CHECK(((DWORD)GetWindowLongW(w,GWL_STYLE)&(WS_POPUP|WS_VISIBLE|WS_CLIPSIBLINGS))==(WS_POPUP|WS_VISIBLE|WS_CLIPSIBLINGS)&&IsWindowVisible(w));
    ShowWindow(w,SW_HIDE);STYLE_CHECK(!((DWORD)GetWindowLongW(w,GWL_STYLE)&WS_VISIBLE)&&!IsWindowVisible(w));
    SetLastError(0);STYLE_CHECK(!SetWindowLongW(w,0,123)&&GetLastError()==ERROR_INVALID_INDEX);
    STYLE_CHECK(GetWindowLongW(w,GWL_EXSTYLE)==WS_EX_TOOLWINDOW);
    SetLastError(0);STYLE_CHECK(!SetWindowLongW((HWND)0xdeadbeef,GWL_EXSTYLE,1)&&GetLastError()==ERROR_INVALID_WINDOW_HANDLE);
    STYLE_CHECK(DestroyWindow(w));
    w=CreateWindowExW(0,c.lpszClassName,L"Destroyed in callback",WS_POPUP,0,0,64,64,0,0,instance,0);
    STYLE_CHECK(w!=0);style_control=3;changed=style_changed;
    STYLE_CHECK(!SetWindowLongW(w,GWL_EXSTYLE,WS_EX_TOOLWINDOW)&&style_changed==changed);
    SetLastError(0);STYLE_CHECK(!SetWindowLongW(w,GWL_EXSTYLE,0)&&GetLastError()==ERROR_INVALID_WINDOW_HANDLE);
    STYLE_CHECK(UnregisterClassW(c.lpszClassName,instance));
    STYLE_CHECK(WindowStyleError==0);
#undef STYLE_CHECK
    return 0;
}
static LRESULT WINAPI ansi_proc(HWND hwnd,UINT message,WPARAM wp,LPARAM lp){
    (void)hwnd;(void)wp;
    if(message==WM_NCCREATE){const CREATESTRUCTA *c=(const CREATESTRUCTA*)lp;return c->lpszName&&c->lpszName[0]=='A';}
    if(message==WM_APP+1)return 42;
    return 0;
}
DWORD WINAPI DisplayMain(void){HDC dc=CreateDCW(L"DISPLAY",0,0,0);
    if(!dc||GetObjectType(dc)!=OBJ_DC)return 11;
    if(GetDeviceCaps(dc,HORZRES)!=1280||GetDeviceCaps(dc,VERTRES)!=720)return 12;
    if(GetDeviceCaps(dc,BITSPIXEL)!=32||GetDeviceCaps(dc,PLANES)!=1||GetDeviceCaps(dc,LOGPIXELSX)!=96)return 13;
    if(GetBkColor(dc)!=RGB(255,255,255)||GetBkMode(dc)!=OPAQUE||GetMapMode(dc)!=MM_TEXT)return 14;
    if(GetDeviceCaps(dc,RASTERCAPS)!=0||DescribePixelFormat(dc,1,0,0)!=0)return 15;
    DisplayStage=1;if(!DeleteDC(dc))return 16;
    if(GetObjectType(dc)||GetDeviceCaps(dc,HORZRES)||DeleteDC(dc))return 17;
    DisplayStage=2;
    HDC memory=CreateCompatibleDC(0),other=CreateCompatibleDC(memory);
    if(!memory||!other||GetObjectType(memory)!=OBJ_MEMDC)return 18;
    HBITMAP stock=GetCurrentObject(memory,OBJ_BITMAP);BITMAP object;
    if(!stock||stock!=GetStockObject(STOCK_LAST+1)||GetObjectType(stock)!=OBJ_BITMAP)return 19;
    if(GetObjectW(stock,sizeof(object),&object)!=sizeof(object)||object.bmWidth!=1||object.bmHeight!=1||object.bmBitsPixel!=1||object.bmBits)return 20;
    DWORD initial[6]={0xff001122,0xff223344,0xff445566,0xff667788,0xff8899aa,0xffaabbcc},copied[6];
    HBITMAP bitmap=CreateBitmap(3,2,1,32,initial);
    if(!bitmap||GetBitmapBits(bitmap,sizeof(copied),copied)!=sizeof(copied))return 21;
    for(int i=0;i<6;i++)if(copied[i]!=initial[i])return 22;
    if(SelectObject(memory,bitmap)!=stock||SelectObject(other,bitmap))return 23;
    if(!DeleteObject(bitmap)||GetCurrentObject(memory,OBJ_BITMAP)!=bitmap)return 24;
    if(SelectObject(memory,stock)!=bitmap||GetObjectType(bitmap))return 25;
    DisplayStage=3;
    BITMAPINFO info={0};info.bmiHeader.biSize=sizeof(BITMAPINFOHEADER);info.bmiHeader.biWidth=3;
    info.bmiHeader.biHeight=-2;info.bmiHeader.biPlanes=1;info.bmiHeader.biBitCount=32;
    void *bits=0;HBITMAP dib=CreateDIBSection(memory,&info,DIB_RGB_COLORS,&bits,0,0);DIBSECTION section;
    if(!dib||!bits||GetObjectW(dib,sizeof(section),&section)!=sizeof(section))return 26;
    if(section.dsBm.bmBits!=bits||section.dsBm.bmWidthBytes!=12||section.dsBmih.biHeight!=2||section.dsBmih.biSizeImage!=24)return 27;
    for(int i=0;i<6;i++)((DWORD*)bits)[i]=initial[i];
    if(GetBitmapBits(dib,sizeof(copied),copied)!=sizeof(copied))return 28;
    for(int i=0;i<6;i++)if(copied[i]!=initial[i])return 29;
    if(SelectObject(memory,dib)!=stock)return 30;
    for(int i=0;i<6;i++)((DWORD*)bits)[i]=0;
    if(StretchDIBits(memory,0,0,3,2,0,0,3,2,initial,&info,DIB_RGB_COLORS,SRCCOPY)!=2)return 34;
    for(int i=0;i<6;i++)if(((DWORD*)bits)[i]!=initial[i])return 35;
    HBITMAP compatible=CreateCompatibleBitmap(memory,4,3);
    if(!compatible||GetObjectW(compatible,sizeof(section),&section)!=sizeof(section)||section.dsBm.bmWidth!=4||section.dsBm.bmHeight!=3||section.dsBm.bmWidthBytes!=16)return 31;
    if(!DeleteObject(compatible)||SelectObject(memory,stock)!=dib||!DeleteObject(dib))return 32;
    if(!DeleteDC(memory)||!DeleteDC(other)||!DeleteObject(stock)||GetObjectType(stock)!=OBJ_BITMAP)return 33;
    DisplayStage=5;
    HICON icon=LoadIconW(0,MAKEINTRESOURCEW(32512)),again=LoadIconW(0,MAKEINTRESOURCEW(32512));
    if(!icon||again!=icon||!DestroyIcon(icon)||LoadIconW(0,MAKEINTRESOURCEW(32512))!=icon)return 36;
    DisplayStage=6;
    DWORD tls=TlsAlloc();if(tls==TLS_OUT_OF_INDEXES||!TlsSetValue(tls,(void*)0x1234)||TlsGetValue(tls)!=(void*)0x1234||!TlsFree(tls)||TlsGetValue(tls))return 37;
    WNDCLASSA cls={0};cls.lpfnWndProc=ansi_proc;cls.hInstance=GetModuleHandleW(0);cls.lpszClassName="BitmapAnsiFixture";
    if(!RegisterClassA(&cls))return 38;
    HWND window=CreateWindowExA(0,cls.lpszClassName,"ANSI original window",0,0,0,64,64,0,0,cls.hInstance,0);
    if(!window||SendMessageA(window,WM_APP+1,0,0)!=42||!DestroyWindow(window)||!UnregisterClassA(cls.lpszClassName,cls.hInstance))return 39;
    DisplayStage=7;
    WCHAR environment[16];
    if(!SetEnvironmentVariableW(L"PC_BITMAP_TEST",L"HeapOwned")||GetEnvironmentVariableW(L"PC_BITMAP_TEST",environment,16)!=9)return 40;
    if(environment[0]!='H'||environment[8]!='d'||!SetEnvironmentVariableW(L"PC_BITMAP_TEST",0))return 41;
    DisplayStage=8;
    const WORD patternBits[2]={0xa000,0x6000};LOGBRUSH brushObject;
    HBITMAP patternBitmap=CreateBitmap(3,2,1,1,patternBits);HBRUSH patternBrush=CreatePatternBrush(patternBitmap);
    if(!patternBitmap||!patternBrush||GetObjectType(patternBrush)!=OBJ_BRUSH||GetObjectW(patternBrush,sizeof(brushObject),&brushObject)!=sizeof(brushObject)||brushObject.lbStyle!=BS_PATTERN||brushObject.lbHatch!=(ULONG_PTR)patternBitmap)return 42;
    if(!DeleteObject(patternBitmap)||GetObjectW(patternBrush,sizeof(brushObject),&brushObject)!=sizeof(brushObject))return 43;
    HBRUSH solidBrush=CreateSolidBrush(RGB(12,34,56));HDC brushDC=CreateCompatibleDC(0);
    HGDIOBJ white=GetCurrentObject(brushDC,OBJ_BRUSH);
    if(!solidBrush||white!=GetStockObject(WHITE_BRUSH)||GetObjectW(solidBrush,sizeof(brushObject),&brushObject)!=sizeof(brushObject)||brushObject.lbColor!=RGB(12,34,56))return 44;
    if(SelectObject(brushDC,patternBrush)!=white||!DeleteObject(patternBrush)||SelectObject(brushDC,solidBrush)!=patternBrush||GetObjectType(patternBrush))return 45;
    if(!DeleteObject(solidBrush)||!DeleteDC(brushDC)||GetObjectType(solidBrush))return 46;
    DisplayStage=9;
    if(GetSysColor(COLOR_BTNHIGHLIGHT)!=RGB(255,255,255)||GetSysColor(COLOR_WINDOWTEXT)||GetSysColor(COLOR_SCROLLBAR)!=RGB(212,208,200)||GetSysColor(999))return 47;
    {DWORD error=window_style_test();if(error)return error;}
    DisplayStage=10;return 77;
}
