#include "PreparedGDI.h"
#import <CoreGraphics/CoreGraphics.h>
#import <CoreText/CoreText.h>

int jn_prepared_gdi_draw_text(uint8_t *pixels,unsigned width,unsigned height,int x,int y,const char *text,size_t bytes,uint32_t color,int background) {
    if(background!=1 || bytes>4096)return 0;
    CGColorSpaceRef space=CGColorSpaceCreateDeviceRGB();if(!space)return 0;
    CGContextRef context=CGBitmapContextCreate(pixels,width,height,8,width*4,space,kCGImageAlphaPremultipliedLast|kCGBitmapByteOrder32Big);
    CGColorSpaceRelease(space);if(!context)return 0;
    CFStringRef string=CFStringCreateWithBytes(NULL,(const UInt8 *)text,(CFIndex)bytes,kCFStringEncodingWindowsLatin1,false);
    CTFontRef font=CTFontCreateWithName(CFSTR("Menlo"),13,NULL);
    if(!string || !font) { if(string)CFRelease(string);if(font)CFRelease(font);CGContextRelease(context);return 0; }
    const void *keys[]={kCTFontAttributeName,kCTForegroundColorFromContextAttributeName};
    const void *values[]={font,kCFBooleanTrue};
    CFDictionaryRef attributes=CFDictionaryCreate(NULL,keys,values,2,&kCFTypeDictionaryKeyCallBacks,&kCFTypeDictionaryValueCallBacks);
    CFAttributedStringRef attributed=attributes ? CFAttributedStringCreate(NULL,string,attributes) : NULL;
    CTLineRef line=attributed ? CTLineCreateWithAttributedString(attributed) : NULL;
    if(line) {
        CGContextTranslateCTM(context,0,height);CGContextScaleCTM(context,1,-1);
        CGContextSetRGBFillColor(context,(color&255)/255.0,((color>>8)&255)/255.0,((color>>16)&255)/255.0,1);
        CGContextSetTextMatrix(context,CGAffineTransformMakeScale(1,-1));
        CGContextSetTextPosition(context,x,y+CTFontGetAscent(font));CTLineDraw(line,context);
        CFRelease(line);
    }
    int drawn=line!=NULL;
    if(attributed)CFRelease(attributed);if(attributes)CFRelease(attributes);CFRelease(font);CFRelease(string);CGContextRelease(context);
    return drawn;
}
