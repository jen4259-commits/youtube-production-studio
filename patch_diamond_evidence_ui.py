"""Patch the existing launcher source, preserve player repair and existing schedules."""
from pathlib import Path
import shutil
from uuid import uuid4
import sys

def edit(text,old,new):
    if text.count(old)!=1:raise ValueError("Unexpected launcher source: "+old[:80])
    return text.replace(old,new,1)

def patch(root):
    view=root/"Sources"/"ContentView.swift"
    runner=root/"Sources"/"PipelineRunner.swift"
    actions=root/"studio_actions.py"
    files={p:p.read_text() for p in (view,runner,actions)}
    if "DIAMOND_EVIDENCE_RECOVERY" in files[view]:
        if 'evidence_import' not in files[actions] or 'openEvidenceURL' not in files[runner]:
            raise ValueError("Partial prior patch. No files changed.")
        print("Evidence controls already present.");return
    v=files[view]
    v=edit(v,'    @State private var confirmBuild = false','''    @State private var confirmBuild = false
    // DIAMOND_EVIDENCE_RECOVERY
    @State private var evidenceCase = ""
    @State private var evidenceURL = ""
    @State private var evidenceRequestID = ""''')
    v=edit(v,'            Text("Open a candidate from Discovery or Trend Radar. Source leads are not verified evidence.").foregroundStyle(.secondary)','''            Text("Open a candidate from Discovery or Trend Radar. Source leads are not verified evidence.").foregroundStyle(.secondary)
            evidenceRecoveryPanel''')
    v=edit(v,'    private var distributionPage: some View {','''    private var evidenceRecoveryPanel: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("EVIDENCE RECOVERY").font(.caption.bold()).foregroundStyle(amethyst)
            HStack {
                TextField("Case name or keywords", text: $evidenceCase)
                Button("Use selected episode") { evidenceCase = runner.selected?.title ?? "" }
                Button("Search MuckRock") {
                    runner.evidenceAction("evidence_search", payload: ["case": evidenceCase])
                }.disabled(runner.running || evidenceCase.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
            }
            HStack {
                TextField("Original public source URL", text: $evidenceURL)
                Button("Open Source") { runner.openEvidenceURL(evidenceURL) }
                Button("Import Evidence") {
                    runner.chooseEvidence(caseName: evidenceCase, source: evidenceURL)
                }.disabled(runner.running || evidenceCase.isEmpty || evidenceURL.isEmpty)
            }
            HStack {
                TextField("MuckRock request ID", text: $evidenceRequestID)
                Button("Retrieve released attachments") {
                    runner.evidenceAction("evidence_fetch", payload: ["case": evidenceCase, "request_id": evidenceRequestID])
                }.disabled(runner.running || evidenceCase.isEmpty || evidenceRequestID.isEmpty)
            }
            Text("Small released PDFs download automatically on retrieval. Large files remain links. Imports reference originals without copying.").font(.caption).foregroundStyle(.secondary)
        }.padding(10).background(Color.white.opacity(0.04)).clipShape(RoundedRectangle(cornerRadius: 8))
    }
    private var distributionPage: some View {''')
    # Replace only source links on the Detective page, not the rest of the UI.
    v=edit(v,'ForEach(runner.sourceLinks) { s in if let u = URL(string: s.url), u.scheme == "https" || u.scheme == "http" { Link(s.label, destination: u) } }','''ForEach(runner.sourceLinks) { s in
                    HStack {
                        Text(s.label).lineLimit(2)
                        Spacer()
                        Button("Use") {
                            evidenceURL = s.url
                            if let u = URL(string: s.url), u.host == "www.muckrock.com" || u.host == "muckrock.com" {
                                let parts = u.pathComponents
                                if let idx = parts.firstIndex(of: "foi"), parts.indices.contains(idx + 1), Int(parts[idx + 1]) != nil { evidenceRequestID = parts[idx + 1] }
                            }
                        }
                        Button("Open Source") { runner.openEvidenceURL(s.url) }
                    }
                }''')
    p=files[runner]
    p=edit(p,'    func startAction(_ action: String, query: String = "") {','''    func openEvidenceURL(_ raw: String) {
        guard let url = URL(string: raw.trimmingCharacters(in: .whitespacesAndNewlines)),
              let scheme = url.scheme?.lowercased(), ["http", "https"].contains(scheme),
              url.host != nil, url.user == nil, url.password == nil else {
            logs += "\\nInvalid public source URL.\\n"; return
        }
        NSWorkspace.shared.open(url)
    }
    func evidenceAction(_ action: String, payload: [String: Any]) {
        guard let data = try? JSONSerialization.data(withJSONObject: payload),
              let query = String(data: data, encoding: .utf8) else { return }
        startAction(action, query: query)
    }
    func chooseEvidence(caseName: String, source: String) {
        guard !running else { return }
        let panel = NSOpenPanel()
        panel.canChooseFiles = true
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = true
        panel.message = "Choose downloaded evidence. Originals remain in place."
        if panel.runModal() == .OK {
            evidenceAction("evidence_import", payload: ["case": caseName, "source_url": source, "paths": panel.urls.map { $0.path }])
        }
    }
    func startAction(_ action: String, query: String = "") {''')
    p=edit(p,'        if action == "inspect" || action == "podcast" { inspectedPath = query; details = []; mediaFiles = []; sourceLinks = [] }','''        if action == "inspect" || action == "podcast" { inspectedPath = query; details = []; mediaFiles = []; sourceLinks = [] }
        if action.hasPrefix("evidence_") { details = []; mediaFiles = []; sourceLinks = [] }''')
    a=files[actions]
    a=edit(a,"choices=['radar','daily','build','autopilot','inspect','podcast']","choices=['radar','daily','build','autopilot','inspect','podcast','evidence_search','evidence_fetch','evidence_import']")
    a=edit(a,"            elif args.action in {'inspect','podcast'}:","            elif args.action.startswith('evidence_'):\n                from diamond_evidence_recovery import dispatch\n                result=dispatch(args)\n            elif args.action in {'inspect','podcast'}:")
    a=edit(a,"    data['reportPath']=report_write(args.output,data,'radar')","    from diamond_evidence_recovery import failed_source_links\n    data['sourceLinks']=failed_source_links(errors)\n    data['reportPath']=report_write(args.output,data,'radar')")
    # Do not alter the existing player code or replace any app files.
    compile(a,str(actions),"exec")
    backup=root/("evidence_patch_backup_"+uuid4().hex[:8])
    backup.mkdir()
    for pth in files:shutil.copy2(pth,backup/pth.name)
    for pth,content in ((view,v),(runner,p),(actions,a)):
        pth.write_text(content)
    print("Evidence controls patched. Backup: "+str(backup))

if __name__=="__main__":
    root=Path(sys.argv[1]) if len(sys.argv)>1 else Path.home()/"JiNXd_Diamond_Diagnostics"/"Autopilot_Source"/"diamond_autopilot"
    patch(root)
