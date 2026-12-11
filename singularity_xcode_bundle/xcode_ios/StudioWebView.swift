import Foundation

#if canImport(SwiftUI) && canImport(WebKit)
import SwiftUI
import WebKit

struct StudioWebView: UIViewRepresentable {
    let url: URL
    let allowFileAccess: Bool

    init(url: URL = URL(string: "http://localhost:3001")!, allowFileAccess: Bool = true) {
        self.url = url
        self.allowFileAccess = allowFileAccess
    }

    func makeCoordinator() -> Coordinator {
        Coordinator()
    }

    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        config.preferences.javaScriptEnabled = true
        config.preferences.setValue(allowFileAccess, forKey: "allowFileAccessFromFileURLs")

        let webView = WKWebView(frame: .zero, configuration: config)
        webView.navigationDelegate = context.coordinator
        webView.isOpaque = false
        webView.backgroundColor = UIColor(red: 0.02, green: 0.03, blue: 0.04, alpha: 1.0)
        webView.scrollView.isScrollEnabled = false
        webView.scrollView.bounces = false

        loadTarget(in: webView)
        return webView
    }

    func updateUIView(_ webView: WKWebView, context: Context) {
        if webView.url != url {
            loadTarget(in: webView)
        }
    }

    private func loadTarget(in webView: WKWebView) {
        if url.isFileURL {
            webView.loadFileURL(url, allowingReadAccessTo: url.deletingLastPathComponent())
        } else {
            let request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 15)
            webView.load(request)
        }
    }

    final class Coordinator: NSObject, WKNavigationDelegate {
        func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
            let nsErr = error as NSError
            print("WKWebView provisional load error [\(nsErr.code)]: \(error.localizedDescription)")
        }

        func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
            let nsErr = error as NSError
            print("WKWebView navigation error [\(nsErr.code)]: \(error.localizedDescription)")
        }
    }
}

struct StudioHostView: View {
    @State private var studioURL = URL(string: "http://localhost:3001")!

    var body: some View {
        ZStack(alignment: .topTrailing) {
            StudioWebView(url: studioURL)
                .ignoresSafeArea()

            HStack(spacing: 8) {
                Button("Local :3001") {
                    studioURL = StudioEndpointValidator.resolveTargetURL(preferredRaw: "http://localhost:3001")
                }
                Button("Bundled HTML") {
                    if let bundled = Bundle.main.url(forResource: "index", withExtension: "html", subdirectory: "frontend") {
                        studioURL = StudioEndpointValidator.resolveTargetURL(preferredRaw: "", bundledHTML: bundled)
                    }
                }
            }
            .font(.caption.bold())
            .padding(.horizontal, 10)
            .padding(.vertical, 6)
            .background(.ultraThinMaterial, in: Capsule())
            .padding()
        }
    }
}
#endif
