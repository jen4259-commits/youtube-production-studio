import Foundation
import AppKit
import PDFKit
import Vision

// Local recognition only. Never writes to the original PDF.
guard CommandLine.arguments.count == 2,
      let document = PDFDocument(url: URL(fileURLWithPath: CommandLine.arguments[1])),
      document.pageCount > 0, document.pageCount <= 24,
      !document.isLocked else {
    FileHandle.standardError.write(Data("PDF unavailable, locked, or exceeds 24-page recognition limit.\n".utf8))
    exit(2)
}
var pages: [String] = []
for index in 0..<document.pageCount {
    try autoreleasepool {
        guard let page = document.page(at: index) else {
            throw NSError(domain: "DiamondPDF", code: 1)
        }
        let bounds = page.bounds(for: .cropBox)
        guard bounds.width > 0, bounds.height > 0 else {
            throw NSError(domain: "DiamondPDF", code: 2)
        }
        let scale = 2600.0 / max(bounds.width, bounds.height)
        let size = NSSize(width: bounds.width * scale, height: bounds.height * scale)
        let image = page.thumbnail(of: size, for: .cropBox)
        var rect = NSRect(origin: .zero, size: image.size)
        guard let cg = image.cgImage(forProposedRect: &rect, context: nil, hints: nil) else {
            throw NSError(domain: "DiamondPDF", code: 3)
        }
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        request.usesLanguageCorrection = false
        request.recognitionLanguages = ["en-US"]
        try VNImageRequestHandler(cgImage: cg, options: [:]).perform([request])
        let lines = (request.results ?? []).compactMap { $0.topCandidates(1).first?.string }
        pages.append("[Page \(index + 1) — machine recognition, review against original]\n" + lines.joined(separator: "\n"))
    }
}
let data = try JSONEncoder().encode(pages)
FileHandle.standardOutput.write(data)
