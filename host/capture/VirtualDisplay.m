// Local, process-owned extended display. Private CoreGraphics API,
// resolved dynamically so unsupported systems fail cleanly.
#import <Foundation/Foundation.h>
#import <AppKit/AppKit.h>
#import <CoreGraphics/CoreGraphics.h>
#import <signal.h>
#import <unistd.h>

@interface NSObject (RCAVirtualDisplay)
- (id)initWithDescriptor:(id)descriptor;
- (id)initWithWidth:(unsigned int)width height:(unsigned int)height refreshRate:(double)rate;
- (BOOL)applySettings:(id)settings;
- (CGDirectDisplayID)displayID;
@end

static volatile sig_atomic_t stopping=0;
static void stop(int sig) { stopping=1; }

int main(int argc, char **argv) {
    @autoreleasepool {
        if(argc>1 && strcmp(argv[1],"--list")==0) {
            CGDirectDisplayID ids[32]; uint32_t count=0;
            if(CGGetOnlineDisplayList(32,ids,&count)!=kCGErrorSuccess) return 1;
            NSMutableArray *out=[NSMutableArray array];
            for(uint32_t i=0;i<count;i++) {
                CGDirectDisplayID did=ids[i]; CGRect b=CGDisplayBounds(did);
                [out addObject:@{@"id":@(did),@"main":@(CGDisplayIsMain(did)!=0),
                    @"virtual":@(CGDisplayVendorNumber(did)==0x5243),
                    @"width":@(b.size.width),@"height":@(b.size.height),
                    @"x":@(b.origin.x),@"y":@(b.origin.y),
                    @"online":@(CGDisplayIsOnline(did)!=0)}];
            }
            NSData *data=[NSJSONSerialization dataWithJSONObject:out options:0 error:NULL];
            fwrite(data.bytes,1,data.length,stdout);puts("");return 0;
        }
        unsigned w=argc>1?(unsigned)atoi(argv[1]):512;
        unsigned h=argc>2?(unsigned)atoi(argv[2]):288;
        if(w<256 || w>1024 || h<144 || h>576 || w*9!=h*16) return 2;
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyProhibited];
        Class desc=NSClassFromString(@"CGVirtualDisplayDescriptor");
        Class display=NSClassFromString(@"CGVirtualDisplay");
        Class settings=NSClassFromString(@"CGVirtualDisplaySettings");
        Class mode=NSClassFromString(@"CGVirtualDisplayMode");
        if(!desc||!display||!settings||!mode) {fprintf(stderr,"Virtual display API unavailable\n");return 3;}
        signal(SIGINT,stop); signal(SIGTERM,stop);
        CGDirectDisplayID primary=CGMainDisplayID();
        id d=[[desc alloc] init];
        @try {
            [d setValue:@"RCA Virtual Display" forKey:@"name"];
            [d setValue:dispatch_get_main_queue() forKey:@"queue"];
            [d setValue:@(w*2) forKey:@"maxPixelsWide"];
            [d setValue:@(h*2) forKey:@"maxPixelsHigh"];
            [d setValue:@(0x5243) forKey:@"vendorID"];
            [d setValue:@(0x0701) forKey:@"productID"];
            [d setValue:@((unsigned)getpid()) forKey:@"serialNum"];
            if ([d respondsToSelector:NSSelectorFromString(@"setSerialNumber:")])
                [d setValue:@((unsigned)getpid()) forKey:@"serialNumber"];
            [d setValue:[NSValue valueWithPoint:NSMakePoint(.3127,.3290)] forKey:@"whitePoint"];
            [d setValue:[NSValue valueWithPoint:NSMakePoint(.64,.33)] forKey:@"redPrimary"];
            [d setValue:[NSValue valueWithPoint:NSMakePoint(.30,.60)] forKey:@"greenPrimary"];
            [d setValue:[NSValue valueWithPoint:NSMakePoint(.15,.06)] forKey:@"bluePrimary"];
            [d setValue:[NSValue valueWithSize:NSMakeSize(w*0.25,h*0.25)] forKey:@"sizeInMillimeters"];
            __attribute__((objc_precise_lifetime)) id v=[[display alloc] initWithDescriptor:d];
            if(!v) {fprintf(stderr,"Virtual display creation failed\n");return 4;}
            id s=[[settings alloc] init];
            [s setValue:@0 forKey:@"hiDPI"];
            [s setValue:@0 forKey:@"rotation"];
            id m=[[mode alloc] initWithWidth:w height:h refreshRate:60.0];
            [s setValue:@[m] forKey:@"modes"];
            if(![v applySettings:s]) {fprintf(stderr,"Virtual display mode rejected\n");return 5;}
            CGDirectDisplayID did=[v displayID];
            for(int i=0;i<60&&!stopping;i++) {
                if(CGDisplayIsOnline(did)) break;
                [[NSRunLoop currentRunLoop] runUntilDate:[NSDate dateWithTimeIntervalSinceNow:.1]];
            }
            if(!CGDisplayIsOnline(did)||CGMainDisplayID()!=primary) {
                fprintf(stderr,"Virtual display not online or primary changed\n");return 6;
            }
            size_t aw=0,ah=0,pw=0,ph=0;
            for(int i=0;i<60&&!stopping;i++) {
                CFArrayRef modes=CGDisplayCopyAllDisplayModes(did,NULL);
                if(modes) {
                    for(CFIndex k=0;k<CFArrayGetCount(modes);k++) {
                        CGDisplayModeRef candidate=(CGDisplayModeRef)CFArrayGetValueAtIndex(modes,k);
                        if(CGDisplayModeGetWidth(candidate)==w && CGDisplayModeGetHeight(candidate)==h &&
                           CGDisplayModeGetPixelWidth(candidate)==w && CGDisplayModeGetPixelHeight(candidate)==h) {
                            if(CGDisplayPixelsWide(did)!=w || CGDisplayPixelsHigh(did)!=h)
                                CGDisplaySetDisplayMode(did,candidate,NULL);
                            break;
                        }
                    }
                    CFRelease(modes);
                }
                CGRect bounds=CGDisplayBounds(did);
                aw=(size_t)bounds.size.width; ah=(size_t)bounds.size.height;
                pw=CGDisplayPixelsWide(did); ph=CGDisplayPixelsHigh(did);
                if(aw==w && ah==h && pw && ph) break;
                [[NSRunLoop currentRunLoop] runUntilDate:[NSDate dateWithTimeIntervalSinceNow:.1]];
            }
            fprintf(stderr,"RCA virtual display %u: bounds %zux%zu, reported pixels %zux%zu\n",did,aw,ah,pw,ph);
            if(!aw||!ah||aw>w||ah>h||aw*9!=ah*16) {
                fprintf(stderr,"Requested mode not negotiated; refusing larger or wrong-aspect fallback\n");return 8;
            }
            printf("%u %zu %zu\n",did,aw,ah);fflush(stdout);
            while(!stopping&&CGDisplayIsOnline(did)) {
                [[NSRunLoop currentRunLoop] runUntilDate:[NSDate dateWithTimeIntervalSinceNow:.2]];
            }
            v=nil;
            fprintf(stderr,"RCA virtual display released\n");
        } @catch(NSException *e) {
            fprintf(stderr,"Virtual display API error: %s\n",e.reason.UTF8String);
            return 9;
        }
    }
    return 0;
}
