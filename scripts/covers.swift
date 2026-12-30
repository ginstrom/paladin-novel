// Run swift scripts/covers.swift from the repo root on macOS.
import AppKit

let directory = URL(fileURLWithPath: "images/next-edition", isDirectory: true)
let painting = NSImage(contentsOf: directory.appendingPathComponent("painting.png"))!
let canvas = NSRect(x: 0, y: 0, width: 1024, height: 1536)
let gold = NSColor(srgbRed: 1, green: 0.81, blue: 0.48, alpha: 1)
let ivory = NSColor(srgbRed: 1, green: 0.95, blue: 0.82, alpha: 1)

func line(_ copy: String, _ face: String, _ width: CGFloat, _ top: CGFloat,
          tracking: CGFloat, color: NSColor) {
    let text = copy as NSString
    func attributes(_ size: CGFloat) -> [NSAttributedString.Key: Any] {
        [.font: NSFont(name: face, size: size)!, .kern: tracking, .foregroundColor: color]
    }
    let a = attributes(100 * (width - tracking * CGFloat(copy.count)) /
                       (text.size(withAttributes: attributes(100)).width - tracking * CGFloat(copy.count)))
    let size = text.size(withAttributes: a)
    let shadow = NSShadow()
    shadow.shadowColor = NSColor.black.withAlphaComponent(0.85)
    shadow.shadowOffset = NSSize(width: 0, height: -3)
    shadow.shadowBlurRadius = 10
    shadow.set()
    text.draw(at: NSPoint(x: (1024 - size.width + tracking) / 2,
                          y: 1536 - top - size.height), withAttributes: a)
}

for language in ["en", "ja"] {
    let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 1024, pixelsHigh: 1536,
        bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
        colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: bitmap)!
    painting.draw(in: canvas)
    if language == "en" {
        line("PALADIN’S", "Baskerville-SemiBold", 910, 36, tracking: 3, color: ivory)
        line("RISE", "Baskerville-SemiBold", 555, 178, tracking: 15, color: gold)
        line("RYAN GINSTROM", "Baskerville-SemiBold", 740, 1418, tracking: 10, color: ivory)
    } else {
        line("聖騎士の", "HiraMinProN-W6", 697, 21, tracking: 6, color: ivory)
        line("目覚め", "HiraMinProN-W6", 508, 205, tracking: 9, color: gold)
        line("ライアン・ジンストロム", "HiraMinProN-W6", 700, 1425, tracking: 6, color: ivory)
    }
    NSGraphicsContext.restoreGraphicsState()
    try bitmap.representation(using: .png, properties: [:])!.write(
        to: directory.appendingPathComponent("cover-\(language).png"))
}
