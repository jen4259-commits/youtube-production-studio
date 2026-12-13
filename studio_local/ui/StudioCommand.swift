import AppKit
import Foundation
import SwiftUI

struct ReleaseStatus: Codable {
    let youtubeAuthOk: Bool
    let youtubeAuthMessage: String
    let channelId: String?
    let archiveRemote: String?
    let clientSecretsFound: Bool?
    let socialSchedulerConfigured: Bool

    enum CodingKeys: String, CodingKey {
        case youtubeAuthOk = "youtube_auth_ok"
        case youtubeAuthMessage = "youtube_auth_message"
        case channelId = "channel_id"
        case archiveRemote = "archive_remote"
        case clientSecretsFound = "client_secrets_found"
        case socialSchedulerConfigured = "social_scheduler_configured"
    }
}

struct TrackerSummary: Codable {
    let total: Int
    let posted: Int
    let ready: Int
    let queued: Int
}

struct TopBuzzword: Codable {
    let epId: String?
    let title: String?
    let score: Int?
    let matchedBuzzwords: [String]?
    let saturationTier: String?

    enum CodingKeys: String, CodingKey {
        case epId = "ep_id"
        case title
        case score
        case matchedBuzzwords = "matched_buzzwords"
        case saturationTier = "saturation_tier"
    }
}

struct TrendKeyword: Codable, Identifiable {
    var id: String { keyword }
    let keyword: String
    let score: Int
    let trend: String
}

struct BibleHost: Codable, Identifiable {
    var id: String { name }
    let name: String
    let role: String
    let perspective: String
}

struct ShowBible: Codable {
    let showTitle: String
    let studio: String
    let version: String
    let closingSignoff: String
    let hosts: [BibleHost]
    let guardrails: [String]

    enum CodingKeys: String, CodingKey {
        case showTitle = "show_title"
        case studio
        case version
        case closingSignoff = "closing_signoff"
        case hosts
        case guardrails
    }
}

struct RunRecord: Codable, Identifiable {
    var id: String { "\(ts)_\(ep)" }
    let ts: String
    let ep: String
    let dept: String
    let status: String
    let note: String
}

struct TrackerCase: Codable, Identifiable, Equatable {
    let id: String
    let volume: String
    let title: String
    let jurisdiction: String
    let claim: String
    let contradiction: String
    let outcome: String
    let advisory: String
    let categories: [String]
    let status: String
    let youtubeId: String
    let youtubeUrl: String
    let sourceVideos: [String]
    let blueprintPath: String
    let folderPath: String

    enum CodingKeys: String, CodingKey {
        case id, volume, title, jurisdiction, claim, contradiction, outcome, advisory, categories, status
        case youtubeId = "youtube_id"
        case youtubeUrl = "youtube_url"
        case sourceVideos = "source_videos"
        case blueprintPath = "blueprint_path"
        case folderPath = "folder_path"
    }
}

struct TrackerSnapshot: Codable {
    let generatedUtc: String
    let trendsUpdatedLocal: String
    let webappIndexPath: String
    let releaseStatus: ReleaseStatus?
    let summary: TrackerSummary
    let topBuzzword: TopBuzzword
    let activeKeywords: [TrendKeyword]
    let bible: ShowBible
    let recentRuns: [RunRecord]
    let cases: [TrackerCase]

    enum CodingKeys: String, CodingKey {
        case generatedUtc = "generated_utc"
        case trendsUpdatedLocal = "trends_updated_local"
        case webappIndexPath = "webapp_index_path"
        case releaseStatus = "release_status"
        case summary
        case topBuzzword = "top_buzzword"
        case activeKeywords = "active_keywords"
        case bible
        case recentRuns = "recent_runs"
        case cases
    }
}

enum RightPaneTab: String, CaseIterable, Identifiable {
    case tracker = "📋 Tracker"
    case scripts = "📜 Scripts & Audio"
    case bible = "🎙️ Bible & Runs"

    var id: String { rawValue }
}

enum CaseStatusFilter: String, CaseIterable, Identifiable {
    case all = "All"
    case queued = "Queued"
    case ready = "Ready"
    case posted = "Posted"

    var id: String { rawValue }
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.regular)
        NSApp.activate(ignoringOtherApps: true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        true
    }
}

@MainActor
final class StudioController: ObservableObject {
    @Published var statusText = "All 15 Departments Online • $0.00 Cost Mode"
    @Published var previewTitle = "Latest Script Preview"
    @Published var previewBody = "Click 'Refresh' to load your newest generated script."
    @Published var isBusy = false
    @Published var isPlayingAudio = false
    @Published var snapshot: TrackerSnapshot?
    @Published var selectedCase: TrackerCase?

    private var audioProcess: Process?
    let studioBase: URL = FileManager.default.homeDirectoryForCurrentUser
        .appendingPathComponent("Desktop/studio_local")

    private var venvPythonPath: String {
        "\(studioBase.path)/.venv/bin/python"
    }

    private var releaseBridgePath: String {
        "\(studioBase.path)/modules/release_bridge.py"
    }

    private var snapshotURL: URL {
        studioBase.appendingPathComponent("audit/tracker_snapshot.json")
    }

    private var studioEnv: [String: String] {
        var env = ProcessInfo.processInfo.environment
        let home = FileManager.default.homeDirectoryForCurrentUser.path
        let venvBin = "\(studioBase.path)/.venv/bin"
        let basePath = "\(venvBin):/opt/homebrew/opt/ffmpeg-full/bin:/opt/homebrew/bin:/usr/local/bin:\(home)/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
        env["PATH"] = env["PATH"].map { "\(basePath):\($0)" } ?? basePath
        return env
    }

    func runShell(
        _ cmd: String,
        label: String,
        extraEnv: [String: String] = [:],
        onSuccess: (@MainActor () -> Void)? = nil
    ) {
        statusText = "Running: \(label)..."
        isBusy = true

        let task = Process()
        task.executableURL = URL(fileURLWithPath: "/bin/zsh")
        task.arguments = ["-c", cmd]
        var env = studioEnv
        for (k, v) in extraEnv {
            env[k] = v
        }
        task.environment = env

        let outPipe = Pipe()
        let errPipe = Pipe()
        task.standardOutput = outPipe
        task.standardError = errPipe

        task.terminationHandler = { [weak self] proc in
            let outData = outPipe.fileHandleForReading.readDataToEndOfFile()
            let errData = errPipe.fileHandleForReading.readDataToEndOfFile()
            let outStr = String(data: outData, encoding: .utf8)?
                .trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            let errStr = String(data: errData, encoding: .utf8)?
                .trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            DispatchQueue.main.async {
                guard let self else { return }
                self.isBusy = false
                if proc.terminationStatus == 0 {
                    let tail = outStr.split(separator: "\n").last.map(String.init)
                    self.statusText = tail.map { "\(label): \($0)" } ?? "Completed: \(label)"
                    onSuccess?()
                } else {
                    let detail = errStr.split(separator: "\n").last.map(String.init) ?? "exit \(proc.terminationStatus)"
                    self.statusText = "Failed (\(label)): \(detail)"
                }
            }
        }

        do {
            try task.run()
        } catch {
            isBusy = false
            statusText = "Failed to launch \(label): \(error.localizedDescription)"
        }
    }

    func launchInTerminal(_ scriptCommand: String, label: String) {
        let cmdURL = studioBase.appendingPathComponent(".last_action.command")
        let body = """
        #!/bin/zsh -l
        export PATH="/opt/homebrew/opt/ffmpeg-full/bin:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
        echo "=== \(label) ==="
        \(scriptCommand)
        rc=$?
        echo ""
        echo "=== Finished (exit $rc) — Press Return to close ==="
        read -r _
        """
        do {
            try body.write(to: cmdURL, atomically: true, encoding: .utf8)
            try FileManager.default.setAttributes([.posixPermissions: 0o755], ofItemAtPath: cmdURL.path)
            NSWorkspace.shared.open(cmdURL)
            statusText = "Opened Terminal for: \(label)"
        } catch {
            statusText = "Failed to open Terminal (\(label)): \(error.localizedDescription)"
        }
    }

    func launchReleaseAction(_ flag: String, epId: String? = nil, label: String) {
        let quotedScript = "\"\(releaseBridgePath)\""
        let arg = epId.map { " \(flag) \"\($0)\"" } ?? " \(flag)"
        launchInTerminal("/opt/homebrew/bin/python3 \(quotedScript)\(arg)", label: label)
    }

    func loadTrackerSnapshot(autoExportIfMissing: Bool = true) {
        if let data = try? Data(contentsOf: snapshotURL),
           let decoded = try? JSONDecoder().decode(TrackerSnapshot.self, from: data) {
            snapshot = decoded
            if let current = selectedCase,
               let updated = decoded.cases.first(where: { $0.id == current.id }) {
                selectedCase = updated
            } else if selectedCase == nil,
                      let topId = decoded.topBuzzword.epId,
                      let topCase = decoded.cases.first(where: { $0.id == topId }) {
                selectedCase = topCase
            }
            return
        }
        if autoExportIfMissing {
            runShell(
                "\"\(venvPythonPath)\" \"\(studioBase.path)/modules/tracker_bridge.py\" --export",
                label: "Load Tracker",
                onSuccess: {
                    self.loadTrackerSnapshot(autoExportIfMissing: false)
                }
            )
        }
    }

    func refreshTracker(withTrends: Bool) {
        let flag = withTrends ? "--refresh-trends" : "--refresh"
        let label = withTrends ? "Live Trends & Tracker" : "Sync Tracker"
        runShell(
            "\"\(venvPythonPath)\" \"\(studioBase.path)/modules/tracker_bridge.py\" \(flag)",
            label: label,
            onSuccess: {
                self.loadTrackerSnapshot(autoExportIfMissing: false)
            }
        )
    }

    func greenlight(brief: String, episodeId: String?) {
        let trimmed = brief.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty || (episodeId?.isEmpty == false) else {
            statusText = "Select a Tracker case or enter a scene idea first."
            return
        }
        var extra: [String: String] = ["STUDIO_BRIEF": trimmed]
        if let ep = episodeId, !ep.isEmpty {
            extra["STUDIO_EPISODE_ID"] = ep
        }
        let label = episodeId.map { "15-Dept Build (\($0))" } ?? "15-Dept Production"
        runShell(
            "\"\(venvPythonPath)\" \"\(studioBase.path)/studio_director.py\" --greenlight-env",
            label: label,
            extraEnv: extra,
            onSuccess: {
                self.loadLatestScript()
                self.loadTrackerSnapshot(autoExportIfMissing: false)
            }
        )
    }

    func selectTopBuzzword() {
        guard let snap = snapshot, let epId = snap.topBuzzword.epId,
              let found = snap.cases.first(where: { $0.id == epId }) else {
            statusText = "No top buzzword case loaded yet."
            return
        }
        selectedCase = found
        statusText = "Selected Top Buzzword Pick: \(found.id)"
    }

    func openPathOrURL(_ raw: String) {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return }
        if trimmed.hasPrefix("http://") || trimmed.hasPrefix("https://"),
           let url = URL(string: trimmed) {
            NSWorkspace.shared.open(url)
        } else {
            NSWorkspace.shared.open(URL(fileURLWithPath: trimmed))
        }
    }

    func loadLatestScript() {
        let dir = studioBase.appendingPathComponent("scripts")
        guard let files = try? FileManager.default.contentsOfDirectory(
            at: dir,
            includingPropertiesForKeys: [.contentModificationDateKey],
            options: [.skipsHiddenFiles]
        ) else {
            previewTitle = "Scripts Folder Empty"
            previewBody = "No .fountain scripts found in \(dir.path)."
            return
        }

        let fountains = files.filter { $0.pathExtension.lowercased() == "fountain" }
        let latest = fountains.sorted { lhs, rhs in
            let lDate = (try? lhs.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate) ?? .distantPast
            let rDate = (try? rhs.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate) ?? .distantPast
            return lDate > rDate
        }.first

        guard let scriptURL = latest,
              let text = try? String(contentsOf: scriptURL, encoding: .utf8) else {
            previewTitle = "No Script Yet"
            previewBody = "Greenlight a Tracker case or scene idea to generate your next .fountain script."
            return
        }

        previewTitle = scriptURL.lastPathComponent
        previewBody = text
    }

    func toggleAudioPlayback() {
        if let proc = audioProcess, proc.isRunning {
            proc.terminate()
            audioProcess = nil
            isPlayingAudio = false
            statusText = "Audio preview stopped"
            return
        }

        let audioDir = studioBase.appendingPathComponent("audio")
        guard let files = try? FileManager.default.contentsOfDirectory(
            at: audioDir,
            includingPropertiesForKeys: [.contentModificationDateKey],
            options: [.skipsHiddenFiles]
        ) else {
            statusText = "No audio folder found"
            return
        }

        let wavs = files.filter { $0.pathExtension.lowercased() == "wav" }
        let sortedWavs = wavs.sorted { lhs, rhs in
            let lMaster = lhs.lastPathComponent.hasSuffix("_master.wav")
            let rMaster = rhs.lastPathComponent.hasSuffix("_master.wav")
            if lMaster != rMaster { return lMaster && !rMaster }
            let lDate = (try? lhs.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate) ?? .distantPast
            let rDate = (try? rhs.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate) ?? .distantPast
            return lDate > rDate
        }

        guard let wavURL = sortedWavs.first else {
            statusText = "No .wav audio master found yet"
            return
        }

        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: "/usr/bin/afplay")
        proc.arguments = [wavURL.path]
        proc.terminationHandler = { [weak self] _ in
            DispatchQueue.main.async {
                self?.audioProcess = nil
                self?.isPlayingAudio = false
                if self?.statusText.hasPrefix("Playing:") == true {
                    self?.statusText = "Finished playing \(wavURL.lastPathComponent)"
                }
            }
        }

        do {
            try proc.run()
            audioProcess = proc
            isPlayingAudio = true
            statusText = "Playing: \(wavURL.lastPathComponent)"
        } catch {
            isPlayingAudio = false
            statusText = "Audio error: \(error.localizedDescription)"
        }
    }
}

@main
struct StudioCommandApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) private var appDelegate

    var body: some Scene {
        WindowGroup {
            ContentView()
                .frame(minWidth: 1150, minHeight: 720)
        }
        .windowStyle(.hiddenTitleBar)
    }
}

struct ContentView: View {
    let bgTop = Color(red: 0.07, green: 0.07, blue: 0.11)
    let bgBottom = Color(red: 0.14, green: 0.08, blue: 0.19)
    let accentGlow = Color(red: 0.95, green: 0.35, blue: 0.15)

    @StateObject private var controller = StudioController()
    @State private var quickBrief = ""
    @State private var rightTab: RightPaneTab = .tracker
    @State private var searchText = ""
    @State private var statusFilter: CaseStatusFilter = .all

    private let departments = [
        "01 Showrunning", "02 Nora & Audio", "03 Cybersecurity",
        "04 Business/IP", "05 5TB Archives", "06 ComfyUI & 3D",
        "07 Talent/LoRAs", "08 Subtitles", "09 GPU Benchmark",
        "10 4K Render Farm", "11 Exec Command", "12 PR & Press",
        "13 Social/Shorts", "14 Facilities", "15 $0.00 Audit"
    ]

    private var filteredCases: [TrackerCase] {
        let all = controller.snapshot?.cases ?? []
        let byStatus: [TrackerCase]
        switch statusFilter {
        case .all:
            byStatus = all
        case .queued:
            byStatus = all.filter { $0.status == "Queued" }
        case .ready:
            byStatus = all.filter { $0.status == "Ready" }
        case .posted:
            byStatus = all.filter { $0.status == "Posted" }
        }
        let q = searchText.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        guard !q.isEmpty else { return byStatus }
        return byStatus.filter { c in
            c.id.lowercased().contains(q)
                || c.title.lowercased().contains(q)
                || c.jurisdiction.lowercased().contains(q)
                || c.categories.joined(separator: " ").lowercased().contains(q)
        }
    }

    private func statusColor(_ status: String) -> Color {
        switch status {
        case "Posted":
            return .green
        case "Ready":
            return .cyan
        default:
            return accentGlow
        }
    }

    var body: some View {
        ZStack {
            LinearGradient(colors: [bgTop, bgBottom], startPoint: .topLeading, endPoint: .bottomTrailing)
                .ignoresSafeArea()

            HStack(spacing: 18) {
                // LEFT COLUMN: COMMANDS, TOP BUZZWORD SPOTLIGHT, GREENLIGHT & 15 DEPARTMENTS
                VStack(spacing: 14) {
                    HStack(alignment: .top) {
                        VStack(alignment: .leading, spacing: 4) {
                            Text("STUDIO COMMAND CENTER")
                                .font(.system(size: 22, weight: .heavy, design: .rounded))
                                .foregroundColor(.white)
                            Text(controller.statusText)
                                .font(.system(size: 12, design: .monospaced))
                                .foregroundColor(accentGlow)
                                .lineLimit(2)
                        }
                        Spacer()
                        VStack(alignment: .trailing, spacing: 5) {
                            HStack(spacing: 8) {
                                HStack(spacing: 5) {
                                    Circle().fill(Color.green).frame(width: 8, height: 8)
                                    Text("5TB CLOUD")
                                        .font(.caption.bold())
                                        .foregroundColor(.white.opacity(0.85))
                                }
                                if let rel = controller.snapshot?.releaseStatus {
                                    if rel.youtubeAuthOk {
                                        Text("YT OAUTH OK")
                                            .font(.system(size: 10, weight: .bold, design: .monospaced))
                                            .foregroundColor(.green)
                                            .padding(.horizontal, 6)
                                            .padding(.vertical, 2)
                                            .background(Color.green.opacity(0.18))
                                            .cornerRadius(5)
                                    } else {
                                        Button("🔑 Re-Auth YT") {
                                            controller.launchReleaseAction("--reauth-youtube", label: "Refresh YouTube OAuth")
                                        }
                                        .buttonStyle(.borderedProminent)
                                        .tint(.red)
                                        .controlSize(.small)
                                    }
                                }
                            }
                            if let s = controller.snapshot?.summary {
                                Text("\(s.total) CASES • \(s.posted) POSTED • \(s.ready) READY • \(s.queued) QUEUED")
                                    .font(.system(size: 10, weight: .bold, design: .monospaced))
                                    .foregroundColor(.white)
                                    .padding(.horizontal, 8)
                                    .padding(.vertical, 3)
                                    .background(accentGlow.opacity(0.28))
                                    .cornerRadius(6)
                            }
                        }
                    }

                    HStack(spacing: 8) {
                        Button("🎙️ Voice Director") {
                            controller.runShell("open \"$HOME/Desktop/Studio Director.command\"", label: "Voice Director")
                        }
                        Button("☁️ Sync 5TB") {
                            controller.runShell(
                                "\"\(controller.studioBase.path)/.venv/bin/python\" \"\(controller.studioBase.path)/sync_studio.py\"",
                                label: "5TB Cloud Sync",
                                onSuccess: {
                                    controller.loadLatestScript()
                                    controller.loadTrackerSnapshot(autoExportIfMissing: false)
                                }
                            )
                        }
                        Button("🔄 Sync Tracker") {
                            controller.refreshTracker(withTrends: false)
                        }
                        .disabled(controller.isBusy)
                        Button("🔥 Live Trends") {
                            controller.refreshTracker(withTrends: true)
                        }
                        .disabled(controller.isBusy)
                        if let webPath = controller.snapshot?.webappIndexPath, !webPath.isEmpty {
                            Button("🌐 Web Tracker") {
                                controller.openPathOrURL(webPath)
                            }
                        }
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(accentGlow)
                    .frame(maxWidth: .infinity, alignment: .leading)

                    if let buzz = controller.snapshot?.topBuzzword, let buzzId = buzz.epId {
                        HStack(spacing: 10) {
                            VStack(alignment: .leading, spacing: 3) {
                                Text("🔥 TOP BUZZWORD PICK: \(buzzId) — \(buzz.title ?? "")")
                                    .font(.system(size: 12, weight: .bold))
                                    .foregroundColor(.white)
                                    .lineLimit(1)
                                if let kws = controller.snapshot?.activeKeywords.prefix(5), !kws.isEmpty {
                                    Text("Rising: " + kws.map { "#\($0.keyword)" }.joined(separator: "  "))
                                        .font(.system(size: 10, design: .monospaced))
                                        .foregroundColor(.orange.opacity(0.9))
                                        .lineLimit(1)
                                }
                            }
                            Spacer()
                            Button("Select \(buzzId)") {
                                controller.selectTopBuzzword()
                                rightTab = .tracker
                            }
                            .buttonStyle(.bordered)
                        }
                        .padding(10)
                        .background(Color.orange.opacity(0.14))
                        .overlay(RoundedRectangle(cornerRadius: 8).stroke(accentGlow.opacity(0.5), lineWidth: 1))
                        .cornerRadius(8)
                    }

                    HStack(spacing: 8) {
                        if let sel = controller.selectedCase {
                            HStack(spacing: 4) {
                                Text(sel.id)
                                    .font(.system(size: 11, weight: .bold, design: .monospaced))
                                    .foregroundColor(.white)
                                Button {
                                    controller.selectedCase = nil
                                } label: {
                                    Image(systemName: "xmark.circle.fill")
                                        .foregroundColor(.white.opacity(0.8))
                                }
                                .buttonStyle(.plain)
                            }
                            .padding(.horizontal, 8)
                            .padding(.vertical, 5)
                            .background(accentGlow)
                            .cornerRadius(6)
                        }

                        TextField(
                            controller.selectedCase == nil
                                ? "Type scene idea or select a Tracker case..."
                                : "Optional director notes for \(controller.selectedCase?.id ?? "")...",
                            text: $quickBrief
                        )
                        .textFieldStyle(.roundedBorder)

                        Button(controller.selectedCase == nil ? "🚀 Greenlight" : "🚀 Greenlight \(controller.selectedCase?.id ?? "")") {
                            let briefCopy = quickBrief
                            let epId = controller.selectedCase?.id
                            quickBrief = ""
                            controller.greenlight(brief: briefCopy, episodeId: epId)
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(.purple)
                        .disabled(controller.isBusy)
                    }

                    LazyVGrid(columns: [GridItem(.adaptive(minimum: 165))], spacing: 8) {
                        ForEach(departments, id: \.self) { dept in
                            HStack {
                                Text(dept)
                                    .font(.system(size: 11, weight: .semibold))
                                    .foregroundColor(.white)
                                Spacer()
                                Text("READY")
                                    .font(.system(size: 9, design: .monospaced))
                                    .foregroundColor(.green)
                            }
                            .padding(8)
                            .background(Color.white.opacity(0.07))
                            .cornerRadius(6)
                        }
                    }

                    Spacer(minLength: 0)
                }
                .frame(maxWidth: .infinity)

                // RIGHT COLUMN: 3-TAB SPLIT PANE (TRACKER, SCRIPTS/AUDIO, SHOW BIBLE & RUNS)
                VStack(alignment: .leading, spacing: 10) {
                    Picker("", selection: $rightTab) {
                        ForEach(RightPaneTab.allCases) { tab in
                            Text(tab.rawValue).tag(tab)
                        }
                    }
                    .pickerStyle(.segmented)

                    switch rightTab {
                    case .tracker:
                        trackerPane
                    case .scripts:
                        scriptsPane
                    case .bible:
                        bibleAndRunsPane
                    }
                }
                .frame(width: 500)
            }
            .padding(20)
        }
        .onAppear {
            controller.loadLatestScript()
            controller.loadTrackerSnapshot()
        }
    }

    @ViewBuilder
    private var trackerPane: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 8) {
                TextField("Search EP-01..200, case title, court...", text: $searchText)
                    .textFieldStyle(.roundedBorder)
                Picker("", selection: $statusFilter) {
                    ForEach(CaseStatusFilter.allCases) { f in
                        Text(f.rawValue).tag(f)
                    }
                }
                .frame(width: 110)
            }

            ScrollView {
                LazyVStack(spacing: 6) {
                    ForEach(filteredCases) { item in
                        let isSelected = controller.selectedCase?.id == item.id
                        Button {
                            controller.selectedCase = item
                        } label: {
                            HStack(spacing: 8) {
                                Text(item.id)
                                    .font(.system(size: 11, weight: .bold, design: .monospaced))
                                    .foregroundColor(.white)
                                    .frame(width: 58, alignment: .leading)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(item.title)
                                        .font(.system(size: 12, weight: .semibold))
                                        .foregroundColor(.white)
                                        .lineLimit(1)
                                    Text(item.jurisdiction.isEmpty ? item.volume : item.jurisdiction)
                                        .font(.system(size: 10))
                                        .foregroundColor(.white.opacity(0.65))
                                        .lineLimit(1)
                                }
                                Spacer()
                                if !item.blueprintPath.isEmpty {
                                    Text("BP")
                                        .font(.system(size: 9, weight: .bold, design: .monospaced))
                                        .foregroundColor(.yellow)
                                        .padding(.horizontal, 4)
                                        .padding(.vertical, 2)
                                        .background(Color.yellow.opacity(0.15))
                                        .cornerRadius(4)
                                }
                                Text(item.status.uppercased())
                                    .font(.system(size: 9, weight: .bold, design: .monospaced))
                                    .foregroundColor(statusColor(item.status))
                                    .padding(.horizontal, 6)
                                    .padding(.vertical, 2)
                                    .background(statusColor(item.status).opacity(0.18))
                                    .cornerRadius(4)
                            }
                            .padding(8)
                            .background(isSelected ? accentGlow.opacity(0.28) : Color.white.opacity(0.06))
                            .overlay(
                                RoundedRectangle(cornerRadius: 6)
                                    .stroke(isSelected ? accentGlow : Color.clear, lineWidth: 1)
                            )
                            .cornerRadius(6)
                        }
                        .buttonStyle(.plain)
                    }
                }
            }
            .frame(maxHeight: 260)
            .background(Color.black.opacity(0.25))
            .cornerRadius(8)

            if let sel = controller.selectedCase {
                ScrollView {
                    VStack(alignment: .leading, spacing: 6) {
                        HStack {
                            Text("\(sel.id) • \(sel.volume)")
                                .font(.system(size: 11, weight: .bold, design: .monospaced))
                                .foregroundColor(accentGlow)
                            Spacer()
                            Text(sel.categories.joined(separator: " • "))
                                .font(.system(size: 10))
                                .foregroundColor(.white.opacity(0.7))
                        }
                        Text(sel.title)
                            .font(.headline)
                            .foregroundColor(.white)
                        if !sel.jurisdiction.isEmpty {
                            Text("Jurisdiction: \(sel.jurisdiction)")
                                .font(.caption)
                                .foregroundColor(.white.opacity(0.75))
                        }
                        if !sel.claim.isEmpty {
                            Text("Official Claim: \(sel.claim)")
                                .font(.system(size: 11))
                                .foregroundColor(.white.opacity(0.9))
                        }
                        if !sel.contradiction.isEmpty {
                            Text("Contradiction: \(sel.contradiction)")
                                .font(.system(size: 11, weight: .medium))
                                .foregroundColor(.orange)
                        }
                        if !sel.outcome.isEmpty {
                            Text("Outcome: \(sel.outcome)")
                                .font(.system(size: 11))
                                .foregroundColor(.green.opacity(0.9))
                        }
                        if !sel.advisory.isEmpty {
                            Text("Advisory: \(sel.advisory)")
                                .font(.system(size: 10, design: .monospaced))
                                .foregroundColor(.yellow.opacity(0.85))
                        }

                        // Primary production & publishing actions
                        HStack(spacing: 8) {
                            Button("🚀 Greenlight") {
                                let notes = quickBrief
                                quickBrief = ""
                                controller.greenlight(brief: notes, episodeId: sel.id)
                            }
                            .buttonStyle(.borderedProminent)
                            .tint(.purple)
                            .disabled(controller.isBusy)

                            Button("☁️ Cloud Build") {
                                controller.runShell(
                                    "/opt/homebrew/bin/python3 \"\(controller.studioBase.path)/modules/release_bridge.py\" --cloud-build-ep \"\(sel.id)\"",
                                    label: "Cloud Build \(sel.id)",
                                    onSuccess: {
                                        controller.loadLatestScript()
                                        controller.loadTrackerSnapshot(autoExportIfMissing: false)
                                    }
                                )
                            }
                            .buttonStyle(.borderedProminent)
                            .tint(.blue)
                            .disabled(controller.isBusy)

                            Button("📺 Release YT") {
                                controller.launchReleaseAction("--release-ep", epId: sel.id, label: "Verified YouTube Release \(sel.id)")
                            }
                            .buttonStyle(.borderedProminent)
                            .tint(.red)

                            Button("📱 Social") {
                                controller.launchReleaseAction("--social-ep", epId: sel.id, label: "Social & Rumble \(sel.id)")
                            }
                            .buttonStyle(.bordered)
                        }
                        .padding(.top, 4)

                        // Reference files & links
                        HStack(spacing: 8) {
                            if !sel.blueprintPath.isEmpty {
                                Button("📄 Blueprint") {
                                    controller.openPathOrURL(sel.blueprintPath)
                                }
                                .buttonStyle(.bordered)
                            }
                            if !sel.folderPath.isEmpty {
                                Button("📁 Folder") {
                                    controller.openPathOrURL(sel.folderPath)
                                }
                                .buttonStyle(.bordered)
                            }
                            if !sel.youtubeId.isEmpty {
                                Button("▶️ Watch YT") {
                                    let url = sel.youtubeUrl.isEmpty
                                        ? "https://youtu.be/\(sel.youtubeId)"
                                        : sel.youtubeUrl
                                    controller.openPathOrURL(url)
                                }
                                .buttonStyle(.bordered)
                            } else if let src = sel.sourceVideos.first {
                                Button("🔗 Source") {
                                    controller.openPathOrURL(src)
                                }
                                .buttonStyle(.bordered)
                            }
                        }
                    }
                    .padding(10)
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
                .background(Color.black.opacity(0.35))
                .cornerRadius(10)
            }
        }
    }

    @ViewBuilder
    private var scriptsPane: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 8) {
                Text(controller.previewTitle)
                    .font(.headline)
                    .foregroundColor(.white)
                    .lineLimit(1)
                    .truncationMode(.middle)
                Spacer()
                Button("🔄 Refresh") {
                    controller.loadLatestScript()
                }
                .buttonStyle(.bordered)
                Button(controller.isPlayingAudio ? "⏹️ Stop" : "▶️ Audio") {
                    controller.toggleAudioPlayback()
                }
                .buttonStyle(.bordered)
                Button("📂 Scripts") {
                    controller.openPathOrURL(controller.studioBase.appendingPathComponent("scripts").path)
                }
                .buttonStyle(.bordered)
                Button("🎬 4K") {
                    controller.openPathOrURL(controller.studioBase.appendingPathComponent("cloud_downloads").path)
                }
                .buttonStyle(.bordered)
            }

            ScrollView {
                Text(controller.previewBody)
                    .font(.system(size: 12, design: .monospaced))
                    .foregroundColor(.white.opacity(0.9))
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(10)
                    .textSelection(.enabled)
            }
            .background(Color.black.opacity(0.35))
            .cornerRadius(10)
        }
    }

    @ViewBuilder
    private var bibleAndRunsPane: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                if let rel = controller.snapshot?.releaseStatus {
                    VStack(alignment: .leading, spacing: 6) {
                        Text("Publishing & OAuth Readiness")
                            .font(.headline)
                            .foregroundColor(.white)
                        Text("YouTube: \(rel.youtubeAuthMessage)")
                            .font(.system(size: 11, design: .monospaced))
                            .foregroundColor(rel.youtubeAuthOk ? .green : .orange)
                        Text("Social Scheduler (TikTok/IG/FB): \(rel.socialSchedulerConfigured ? "Configured" : "Not configured (Rumble staging active; needs social_config.json + JINXD_SCHEDULER_KEY)")")
                            .font(.system(size: 11))
                            .foregroundColor(.white.opacity(0.8))
                        if !rel.youtubeAuthOk {
                            Button("🔑 Re-Authorize YouTube in Browser") {
                                controller.launchReleaseAction("--reauth-youtube", label: "Refresh YouTube OAuth")
                            }
                            .buttonStyle(.borderedProminent)
                            .tint(.red)
                        }
                    }
                    .padding(10)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(Color.black.opacity(0.35))
                    .cornerRadius(10)
                }

                if let bible = controller.snapshot?.bible {
                    VStack(alignment: .leading, spacing: 6) {
                        Text("\(bible.showTitle) • \(bible.studio) (\(bible.version))")
                            .font(.headline)
                            .foregroundColor(.white)
                        Text("Closing Sign-off: \"\(bible.closingSignoff)\"")
                            .font(.caption)
                            .foregroundColor(accentGlow)
                        ForEach(bible.hosts) { host in
                            VStack(alignment: .leading, spacing: 2) {
                                Text("\(host.name) — \(host.role)")
                                    .font(.system(size: 12, weight: .bold))
                                    .foregroundColor(.white)
                                Text(host.perspective)
                                    .font(.system(size: 11))
                                    .foregroundColor(.white.opacity(0.8))
                            }
                            .padding(8)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .background(Color.white.opacity(0.06))
                            .cornerRadius(6)
                        }
                    }
                    .padding(10)
                    .background(Color.black.opacity(0.35))
                    .cornerRadius(10)
                }

                VStack(alignment: .leading, spacing: 6) {
                    Text("Recent Studio Runs (local_command.db)")
                        .font(.headline)
                        .foregroundColor(.white)
                    let runs = controller.snapshot?.recentRuns ?? []
                    if runs.isEmpty {
                        Text("No logged runs yet.")
                            .font(.caption)
                            .foregroundColor(.white.opacity(0.7))
                    } else {
                        ForEach(runs) { r in
                            VStack(alignment: .leading, spacing: 2) {
                                HStack {
                                    Text(r.ep)
                                        .font(.system(size: 11, weight: .bold, design: .monospaced))
                                        .foregroundColor(accentGlow)
                                    Spacer()
                                    Text(r.status)
                                        .font(.system(size: 10, weight: .bold, design: .monospaced))
                                        .foregroundColor(.green)
                                }
                                Text(r.ts)
                                    .font(.system(size: 9, design: .monospaced))
                                    .foregroundColor(.white.opacity(0.55))
                                if !r.note.isEmpty {
                                    Text(r.note)
                                        .font(.system(size: 10))
                                        .foregroundColor(.white.opacity(0.8))
                                        .lineLimit(2)
                                }
                            }
                            .padding(8)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .background(Color.white.opacity(0.06))
                            .cornerRadius(6)
                        }
                    }
                }
                .padding(10)
                .background(Color.black.opacity(0.35))
                .cornerRadius(10)
            }
        }
    }
}
