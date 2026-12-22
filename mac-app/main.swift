// Auto-Cut as a Mac app: a window around the local editor inside the bundle.
import Cocoa
import WebKit
import UniformTypeIdentifiers

// The editor runs in its own process group. It stops when the app quits or crashes, because stdin closes.
let server = """
import os, signal, sys, threading
os.setpgrp()
def watch():
    sys.stdin.read()
    os.killpg(0, signal.SIGINT)
threading.Thread(target=watch, daemon=True).start()
from autocut.__main__ import edit
from autocut.web import serve
serve(edit, open_browser=False)
"""

final class App: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate {
    var window: NSWindow!
    var web: WKWebView!
    var process = Process()
    var input = Pipe()
    var origin: URL?
    var printed = ""
    var quitting = false
    var restarted = false
    var activity: NSObjectProtocol?
    let log = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Logs/Auto-Cut.log")
    // Auto-Cut --self-test DIR [--input FILE] edits FILE or the bundled sample, saves the results and a picture
    // of the window, and quits.
    let selfTest = App.argument("--self-test"), testInput = App.argument("--input")

    static func argument(_ name: String) -> URL? {
        let a = CommandLine.arguments
        guard let i = a.firstIndex(of: name), i + 1 < a.count else { return nil }
        return URL(fileURLWithPath: a[i + 1])
    }

    // MARK: Start

    func applicationDidFinishLaunching(_ note: Notification) {
        menu()
        let settings = WKWebViewConfiguration()
        settings.websiteDataStore = .nonPersistent()
        web = WKWebView(frame: .zero, configuration: settings)
        web.navigationDelegate = self
        web.uiDelegate = self
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1100, height: 850),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = "Auto-Cut"
        window.minSize = NSSize(width: 640, height: 560)
        window.contentView = web
        window.isReleasedWhenClosed = false
        window.center()
        window.setFrameAutosaveName("main")
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        launch()
    }

    func launch() {
        web.loadHTMLString("<body style='font:15px -apple-system;color:#667;display:grid;place-items:center;height:95vh'>Starting Auto-Cut…", baseURL: nil)
        origin = nil
        printed = ""
        process = Process()
        input = Pipe()
        let files = FileManager.default
        let bundle = Bundle.main.resourceURL!
        let data = files.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("Auto-Cut")
        try? files.createDirectory(at: data, withIntermediateDirectories: true)
        files.createFile(atPath: log.path, contents: nil)
        let logFile = try? FileHandle(forWritingTo: log)
        process.executableURL = bundle.appendingPathComponent("python/bin/python3")
        process.arguments = ["-B", "-u", "-c", server]
        process.currentDirectoryURL = bundle.appendingPathComponent("editor")
        // The bundle is signed, so models and caches go to Application Support.
        process.environment = ProcessInfo.processInfo.environment.merging([
            "AUTOCUT_DATA": data.path, "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1",
        ]) { $1 }
        let output = Pipe()
        process.standardInput = input
        process.standardOutput = output
        process.standardError = logFile ?? FileHandle.nullDevice
        output.fileHandleForReading.readabilityHandler = { handle in
            let data = handle.availableData
            if data.isEmpty { handle.readabilityHandler = nil; return }
            DispatchQueue.main.async { self.read(String(decoding: data, as: UTF8.self), logFile) }
        }
        process.terminationHandler = { _ in
            DispatchQueue.main.async {
                if !self.quitting { self.offerRestart("The editor stopped.", "An edit in progress is lost. Your original recordings are kept.") }
            }
        }
        do { try process.run() } catch { offerRestart("The editor could not start.", error.localizedDescription) }
    }

    func read(_ text: String, _ logFile: FileHandle?) {
        if origin != nil { logFile?.write(Data(text.utf8)); return }
        printed += text
        // The first line is the private session address, so it does not go to the log.
        guard let end = printed.firstIndex(of: "\n"), let url = URL(string: String(printed[..<end])) else { return }
        origin = url
        web.load(URLRequest(url: url))
    }

    func offerRestart(_ title: String, _ text: String) {
        if selfTest != nil {
            if restarted { return alert(title, text) }
            restarted = true
            return launch()
        }
        origin = nil
        let box = NSAlert()
        box.messageText = title
        box.informativeText = text
        box.addButton(withTitle: "Restart Editor")
        box.addButton(withTitle: "Show Log")
        box.addButton(withTitle: "Quit")
        switch box.runModal() {
        case .alertFirstButtonReturn: launch()
        case .alertSecondButtonReturn: showLog(); offerRestart(title, text)
        default: NSApp.terminate(nil)
        }
    }

    // MARK: Page

    func webViewWebContentProcessDidTerminate(_ view: WKWebView) {
        if let url = origin { view.load(URLRequest(url: url)) }
    }

    func webView(_ view: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { return decisionHandler(.cancel) }
        if url.scheme == "about" || url.scheme == "blob" { return decisionHandler(.allow) }
        guard let home = origin, url.host == home.host, url.port == home.port else { return decisionHandler(.cancel) }
        decisionHandler(action.shouldPerformDownload ? .download : .allow)
    }

    func webView(_ view: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) {
        download.delegate = self
    }

    func webView(_ view: WKWebView, didFinish navigation: WKNavigation!) {
        guard selfTest != nil, view.url == origin else { return }
        // First check that a stopped editor can be started again in the same window.
        if restarted { runSelfTest() } else { kill(process.processIdentifier, SIGKILL) }
    }

    func webView(_ view: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        if selfTest != nil { return completionHandler(testInput.map { [$0] }) }
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.allowedContentTypes = [.audio, .mpeg4Movie]
        panel.beginSheetModal(for: window) { completionHandler($0 == .OK ? panel.urls : nil) }
    }

    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse, suggestedFilename: String,
                  completionHandler: @escaping (URL?) -> Void) {
        if let folder = selfTest { return completionHandler(folder.appendingPathComponent(suggestedFilename)) }
        let panel = NSSavePanel()
        panel.nameFieldStringValue = suggestedFilename
        panel.beginSheetModal(for: window) { answer in
            guard answer == .OK, let url = panel.url else { return completionHandler(nil) }
            // The save panel has already asked about replacing an existing file.
            if FileManager.default.fileExists(atPath: url.path) { try? FileManager.default.trashItem(at: url, resultingItemURL: nil) }
            completionHandler(url)
        }
    }

    func download(_ download: WKDownload, didFailWithError error: Error, resumeData: Data?) {
        if (error as NSError).code != NSURLErrorCancelled { alert("The file could not be saved.", error.localizedDescription) }
    }

    // MARK: Quit

    func applicationShouldTerminateAfterLastWindowClosed(_ app: NSApplication) -> Bool { true }

    func applicationShouldTerminate(_ app: NSApplication) -> NSApplication.TerminateReply {
        if quitting || selfTest != nil || origin == nil { return .terminateNow }
        web.evaluateJavaScript("!document.getElementById('busy').hidden") { busy, _ in
            var leave = true
            if busy as? Bool == true {
                let box = NSAlert()
                box.messageText = "An edit is in progress."
                box.informativeText = "If you quit now, the edit is lost. Your original recordings are kept."
                box.addButton(withTitle: "Keep Editing")
                box.addButton(withTitle: "Quit")
                leave = box.runModal() == .alertSecondButtonReturn
                if !leave { self.window.makeKeyAndOrderFront(nil) }
            }
            NSApp.reply(toApplicationShouldTerminate: leave)
        }
        return .terminateLater
    }

    func applicationWillTerminate(_ note: Notification) {
        quitting = true
        guard process.isRunning else { return }
        try? input.fileHandleForWriting.close()
        let limit = Date().addingTimeInterval(4)
        while process.isRunning && Date() < limit { usleep(50_000) }
        if process.isRunning { kill(-process.processIdentifier, SIGKILL) }
    }

    // MARK: Menu and messages

    func menu() {
        let bar = NSMenu()
        func add(_ title: String, _ items: [NSMenuItem]) {
            let top = NSMenuItem(), sub = NSMenu(title: title)
            items.forEach(sub.addItem)
            top.submenu = sub
            bar.addItem(top)
        }
        func item(_ title: String, _ action: Selector, _ key: String = "") -> NSMenuItem {
            NSMenuItem(title: title, action: action, keyEquivalent: key)
        }
        add("Auto-Cut", [item("About Auto-Cut", #selector(NSApplication.orderFrontStandardAboutPanel(_:))), .separator(),
                         item("Hide Auto-Cut", #selector(NSApplication.hide(_:)), "h"), .separator(),
                         item("Quit Auto-Cut", #selector(NSApplication.terminate(_:)), "q")])
        add("Edit", [item("Copy", #selector(NSText.copy(_:)), "c"), item("Select All", #selector(NSText.selectAll(_:)), "a")])
        add("Window", [item("Minimize", #selector(NSWindow.performMiniaturize(_:)), "m"),
                       item("Close", #selector(NSWindow.performClose(_:)), "w")])
        add("Help", [item("Show Log", #selector(showLog))])
        NSApp.mainMenu = bar
    }

    @objc func showLog() { NSWorkspace.shared.open(log) }

    func alert(_ title: String, _ text: String) {
        if selfTest != nil { print("FAIL", title, text); exit(1) }
        let box = NSAlert()
        box.messageText = title
        box.informativeText = text
        box.runModal()
    }

    // MARK: Self-test

    func runSelfTest() {
        web.callAsyncJavaScript("""
        const $ = id => document.getElementById(id), wait = async (ok, s) => {
          for (let i = 0; i < s * 5; i++) { if (ok()) return; await new Promise(r => setTimeout(r, 200)); }
          throw Error('timeout'); };
        $(own ? 'browse' : 'example').click(); await wait(() => !$('edit').disabled, 20);
        $('edit').click(); await wait(() => !$('ready').hidden || !$('error').hidden, 5400);
        if (!$('error').hidden) throw Error($('error').textContent);
        await wait(() => $('sound').readyState > 0, 20);
        for (const a of $('downloads').children) { a.click(); await new Promise(r => setTimeout(r, 1500)); }
        return document.querySelector('.duration').innerText + ' | ' + $('sound').duration + ' | ' + $('saved').textContent;
        """, arguments: ["own": testInput != nil], in: nil, in: .page) { answer in
            switch answer {
            case .failure(let error): self.alert("Self-test failed.", "\(error)")
            case .success(let text):
                print("PASS", text)
                self.web.takeSnapshot(with: nil) { image, _ in
                    if let data = image?.tiffRepresentation, let png = NSBitmapImageRep(data: data)?.representation(using: .png, properties: [:]) {
                        try? png.write(to: self.selfTest!.appendingPathComponent("window.png"))
                    }
                    NSApp.terminate(nil)
                }
            }
        }
    }
}

setvbuf(stdout, nil, _IOLBF, 0)
let app = NSApplication.shared
let delegate = App()
delegate.activity = ProcessInfo.processInfo.beginActivity(options: .userInitiatedAllowingIdleSystemSleep, reason: "Editing audio")
app.setActivationPolicy(.regular)
app.delegate = delegate
app.run()
