import Foundation

public struct StudioEndpointValidator: Sendable {
    public static func parseEndpoint(raw: String) -> URL? {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty,
              let url = URL(string: trimmed),
              let scheme = url.scheme?.lowercased() else {
            return nil
        }
        guard scheme == "http" || scheme == "https" || scheme == "file" else {
            return nil
        }
        return url
    }

    public static func resolveTargetURL(
        preferredRaw: String,
        fallbackRaw: String = "http://localhost:3001",
        bundledHTML: URL? = nil
    ) -> URL {
        if let preferred = parseEndpoint(raw: preferredRaw) {
            return preferred
        }
        if let bundled = bundledHTML {
            return bundled
        }
        return parseEndpoint(raw: fallbackRaw) ?? URL(fileURLWithPath: "/tmp/index.html")
    }
}
