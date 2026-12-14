import Foundation
import AppKit
import ScreenCaptureKit
import CoreMedia
import CoreVideo
import CoreGraphics

func log(_ message:String){
    FileHandle.standardError.write(Data((message+"\n").utf8))
}

// Capture a single PiP window, never a screen. Output 4:3 luma, one byte/pixel.
final class Capture:NSObject, SCStreamOutput, SCStreamDelegate {
    private var stream:SCStream?
    private var win:SCWindow?
    private var frames=0
    private var limit=0
    private var width=192
    private var height=144
    func stream(_ stream:SCStream,didStopWithError error:Error){
        log("Capture stopped: \(error)")
        exit(1)
    }
    func stream(_ stream:SCStream,didOutputSampleBuffer sample:CMSampleBuffer,of type:SCStreamOutputType){
        guard type == .screen, sample.isValid,
          let info=(CMSampleBufferGetSampleAttachmentsArray(sample,createIfNecessary:false) as? [[SCStreamFrameInfo:Any]])?.first,
          let raw=info[.status] as? Int, SCFrameStatus(rawValue:raw) == .complete,
          let image=sample.imageBuffer else {return}
        CVPixelBufferLockBaseAddress(image,.readOnly)
        defer { CVPixelBufferUnlockBaseAddress(image,.readOnly) }
        guard CVPixelBufferGetWidth(image)==width, CVPixelBufferGetHeight(image)==height,
          let base=CVPixelBufferGetBaseAddress(image) else {return}
        let stride=CVPixelBufferGetBytesPerRow(image)
        var data=Data(count:width*height)
        data.withUnsafeMutableBytes { (dst: UnsafeMutableRawBufferPointer) in
            for y in 0..<height {
                let row=base.advanced(by:stride*y).assumingMemoryBound(to:UInt8.self)
                for x in 0..<width {
                    let i=4*x
                    let luma=29*Int(row[i])+150*Int(row[i+1])+77*Int(row[i+2])
                    dst[width*y+x]=UInt8((luma+128)>>8)
                }
            }
        }
        FileHandle.standardOutput.write(data)
        frames+=1
        if limit>0 && frames>=limit {exit(0)}
    }
    @MainActor func run() async throws {
        let args=CommandLine.arguments
        let needle=args.count>1 ? args[1] : "Bad Apple"
        if args.count>2 {limit=Int(args[2]) ?? 0}
        if args.count>3 && args[3]=="hires" {width=384; height=288}
        if args.count>3 && args[3]=="wide" {width=480; height=288}
        if args.count>3 && args[3]=="interlace" {width=768; height=576}
        guard CGPreflightScreenCaptureAccess() else {log("Screen Recording permission required for Terminal");exit(2)}
        let content=try await SCShareableContent.excludingDesktopWindows(true,onScreenWindowsOnly:true)
        let candidates=content.windows.filter{ w in
          w.windowLayer>0 && w.frame.width>=100 && w.frame.width<1000 &&
          abs(w.frame.width/w.frame.height-4.0/3.0)<0.06 &&
          w.title?.localizedCaseInsensitiveContains(needle)==true
        }
        guard candidates.count==1,let w=candidates.first else {log("Expected one 4:3 PiP matching \(needle), found \(candidates.count)");exit(3)}
        win=w
        log("PiP \(w.windowID) \(w.owningApplication?.applicationName ?? "") \(w.frame) -> \(width)x\(height)")
        let cfg=SCStreamConfiguration()
        cfg.width=width; cfg.height=height
        cfg.showsCursor=false
        cfg.capturesAudio=false
        cfg.ignoreShadowsSingleWindow=true
        cfg.shouldBeOpaque=true

        cfg.queueDepth=3
        cfg.minimumFrameInterval=CMTime(value:1,timescale:25)
        cfg.pixelFormat=kCVPixelFormatType_32BGRA
        let s=SCStream(filter:SCContentFilter(desktopIndependentWindow:w),configuration:cfg,delegate:self)
        stream=s
        try s.addStreamOutput(self,type:.screen,sampleHandlerQueue:DispatchQueue(label:"rca.pip"))
        try await s.startCapture()
        while true {
            try await Task.sleep(nanoseconds:1_000_000_000)
            let windows=CGWindowListCopyWindowInfo([.optionIncludingWindow],w.windowID) as? [[String:Any]]
            guard let item=windows?.first, (item["kCGWindowName"] as? String)?.localizedCaseInsensitiveContains(needle)==true else {
                log("PiP closed or title changed");exit(0)
            }
        }
    }
}
@main struct Main {
    @MainActor static func main() async throws {
        _ = NSApplication.shared
        try await Capture().run()
    }
}
