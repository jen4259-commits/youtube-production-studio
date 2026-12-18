import Foundation

@main
struct StudioEndpointValidatorTestsRunner {
    static func main() {
        guard let u1 = StudioEndpointValidator.parseEndpoint(raw: "  http://localhost:3001  "),
              u1.absoluteString == "http://localhost:3001" else {
            fatalError("Expected valid http://localhost:3001 URL")
        }

        let bundleFile = URL(fileURLWithPath: "/tmp/studio_bundle/index.html")
        let u2 = StudioEndpointValidator.resolveTargetURL(preferredRaw: "not-a-valid-url", bundledHTML: bundleFile)
        guard u2 == bundleFile else {
            fatalError("Expected fallback to bundledHTML URL")
        }

        let u3 = StudioEndpointValidator.resolveTargetURL(preferredRaw: "   ", fallbackRaw: "https://example.studio.local")
        guard u3.absoluteString == "https://example.studio.local" else {
            fatalError("Expected fallbackRaw URL")
        }

        guard StudioEndpointValidator.parseEndpoint(raw: "javascript:void(0)") == nil,
              StudioEndpointValidator.parseEndpoint(raw: "") == nil else {
            fatalError("Expected invalid/unsafe endpoints to return nil")
        }

        print("VALIDATOR_SUITE_PASSED")
    }
}
