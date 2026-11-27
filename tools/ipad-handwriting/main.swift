import AppKit
import AVFoundation
import CoreImage
import CoreMediaIO
import ImageIO
import UniformTypeIdentifiers
import CryptoKit

let supportDirectory = FileManager.default.homeDirectoryForCurrentUser
    .appendingPathComponent("Library/Application Support/HandwritingBridge", isDirectory: true)

// Small connection log for diagnosing reconnect problems; rotated so it never grows large.
private let logQueue = DispatchQueue(label: "handwriting.log")
private let logFormatter: DateFormatter = { let f = DateFormatter(); f.dateFormat = "yyyy-MM-dd HH:mm:ss.SSS"; return f }()
func logEvent(_ message: String) {
    let now = Date()
    logQueue.async {
        let url = supportDirectory.appendingPathComponent("events.log")
        let line = Data("\(logFormatter.string(from: now)) [\(getpid())] \(message)\n".utf8)
        do {
            let manager = FileManager.default
            if let size = try? manager.attributesOfItem(atPath: url.path)[.size] as? Int, size > 256_000 {
                let old = supportDirectory.appendingPathComponent("events.1.log")
                if manager.fileExists(atPath: old.path) { try manager.removeItem(at: old) }
                try manager.moveItem(at: url, to: old)
            }
            if !manager.fileExists(atPath: url.path) { try line.write(to: url); return }
            let handle = try FileHandle(forWritingTo: url)
            defer { try? handle.close() }
            try handle.seekToEnd()
            try handle.write(contentsOf: line)
        } catch {
            NSLog("HandwritingBridge log write failed: %@", error.localizedDescription)
        }
    }
}

// Only the most recent frame is kept. All writes happen on the capture queue.
final class FrameStore {
    let directory: URL
    private(set) var sequence = 0
    private var lastDigest: String?
    let sessionID = UUID().uuidString
    init(_ directory: URL) throws {
        self.directory = directory
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true,
                                               attributes: [.posixPermissions: 0o700])
    }
    func state(_ mode: String, message: String, device: String = "", frame: Date? = nil, digest: String? = nil) throws {
        var data: [String: Any] = ["mode": mode, "message": message, "device": device,
            "updated_at": Date().timeIntervalSince1970, "session_id": sessionID, "sequence": sequence]
        if let frame = frame { data["frame_at"] = frame.timeIntervalSince1970 }
        if let digest = digest { data["frame_sha256"] = digest }
        if mode != "sharing" {
            lastDigest = nil
            let latest = directory.appendingPathComponent("latest.png")
            if FileManager.default.fileExists(atPath: latest.path) { try FileManager.default.removeItem(at: latest) }
        }
        let bytes = try JSONSerialization.data(withJSONObject: data, options: [.prettyPrinted, .sortedKeys])
        try bytes.write(to: directory.appendingPathComponent("status.json"), options: .atomic)
    }
    // Unchanged screen: keep latest.png, only move the freshness timestamp.
    func refresh(device: String) throws {
        guard let digest = lastDigest else { return }
        try state("sharing", message: "正在共享", device: device, frame: Date(), digest: digest)
    }
    func save(_ image: CGImage, device: String) throws {
        let data = NSMutableData()
        guard let destination = CGImageDestinationCreateWithData(data, UTType.png.identifier as CFString, 1, nil) else {
            throw NSError(domain: "HandwritingBridge", code: 1)
        }
        CGImageDestinationAddImage(destination, image, nil)
        guard CGImageDestinationFinalize(destination) else { throw NSError(domain: "HandwritingBridge", code: 2) }
        let bytes = data as Data
        let digest = SHA256.hash(data: bytes).map { String(format: "%02x", $0) }.joined()
        try bytes.write(to: directory.appendingPathComponent("latest.png"), options: .atomic)
        sequence += 1
        lastDigest = digest
        try state("sharing", message: "正在共享", device: device, frame: Date(), digest: digest)
    }
}

// The CMIO switch makes USB screen devices visible to this process only.
@discardableResult func allowScreenCaptureDevices(_ allow: Bool) -> OSStatus {
    var property = CMIOObjectPropertyAddress(mSelector: CMIOObjectPropertySelector(kCMIOHardwarePropertyAllowScreenCaptureDevices),
        mScope: CMIOObjectPropertyScope(kCMIOObjectPropertyScopeGlobal), mElement: CMIOObjectPropertyElement(kCMIOObjectPropertyElementMain))
    var enabled: UInt32 = allow ? 1 : 0
    return CMIOObjectSetPropertyData(CMIOObjectID(kCMIOObjectSystemObject), &property, 0, nil, UInt32(MemoryLayout<UInt32>.size), &enabled)
}

func captureDevices() -> [AVCaptureDevice] {
    allowScreenCaptureDevices(true)
    let external = AVCaptureDevice.DiscoverySession(deviceTypes: [.external], mediaType: nil, position: .unspecified).devices
    // USB iPad screen devices may be exposed only as legacy muxed devices.
    let muxed = AVCaptureDevice.devices(for: .muxed)
    var seen = Set<String>()
    return (external + muxed).filter {
        seen.insert($0.uniqueID).inserted && ($0.hasMediaType(.muxed) || $0.localizedName.localizedCaseInsensitiveContains("iPad"))
    }.sorted { $0.localizedName < $1.localizedName }
}

final class CaptureEngine: NSObject, AVCaptureVideoDataOutputSampleBufferDelegate {
    private let queue = DispatchQueue(label: "handwriting.capture")
    private let context = CIContext(options: [.cacheIntermediates: false])
    private let store: FrameStore
    private var session: AVCaptureSession?
    private var deviceName = ""
    private var lastFrame: Date?
    private var lastSaved = Date.distantPast
    private var started = Date.distantPast
    private var watchdog: DispatchSourceTimer?
    var changed: ((String, String) -> Void)?
    var frame: ((Int, Int) -> Void)?
    var sessionChanged: ((AVCaptureSession?) -> Void)?
    var noFrames: (() -> Void)?
    private var lastPixels: SHA256.Digest?
    private var errorObserver: NSObjectProtocol?

    init(store: FrameStore) { self.store = store; super.init() }
    private func report(_ mode: String, _ message: String) {
        do { try store.state(mode, message: message, device: deviceName) }
        catch { DispatchQueue.main.async { self.changed?("error", "无法保存共享画面：\(error.localizedDescription)") }; return }
        DispatchQueue.main.async { self.changed?(mode, message) }
    }
    func waiting(_ message: String) { queue.async { self.report("waiting", message) } }
    func start(_ device: AVCaptureDevice) {
        queue.async {
            self.endSession()
            self.deviceName = device.localizedName
            self.report("connecting", "正在连接 \(device.localizedName)…")
            do {
                let session = AVCaptureSession()
                session.beginConfiguration()
                if session.canSetSessionPreset(.high) { session.sessionPreset = .high }
                let input = try AVCaptureDeviceInput(device: device)
                guard session.canAddInput(input) else { throw NSError(domain: "HandwritingBridge", code: 3,
                    userInfo: [NSLocalizedDescriptionKey: "无法打开所选设备，请确认 iPad 已解锁并信任此电脑。"] ) }
                session.addInput(input)
                let output = AVCaptureVideoDataOutput()
                output.alwaysDiscardsLateVideoFrames = true
                output.videoSettings = [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA]
                output.setSampleBufferDelegate(self, queue: self.queue)
                guard session.canAddOutput(output) else { throw NSError(domain: "HandwritingBridge", code: 4,
                    userInfo: [NSLocalizedDescriptionKey: "设备没有提供可读取的屏幕画面。"] ) }
                session.addOutput(output)
                session.commitConfiguration()
                self.session = session
                self.started = Date()
                self.lastFrame = nil
                self.lastSaved = .distantPast
                self.lastPixels = nil
                logEvent("start session: \(device.localizedName) \(device.uniqueID) connected=\(device.isConnected) suspended=\(device.isSuspended)")
                self.errorObserver = NotificationCenter.default.addObserver(forName: AVCaptureSession.runtimeErrorNotification,
                                                                            object: session, queue: nil) { [weak self] note in
                    self?.queue.async {
                        guard let self = self, self.session === session else { return }
                        logEvent("session runtime error: \(String(describing: note.userInfo?[AVCaptureSessionErrorKey]))")
                        self.endSession()
                        self.report("waiting", "画面中断，正在重新连接…")
                    }
                }
                DispatchQueue.main.async { self.sessionChanged?(session) }
                session.startRunning()
                let timer = DispatchSource.makeTimerSource(queue: self.queue)
                timer.schedule(deadline: .now() + 2, repeating: 2)
                timer.setEventHandler { [weak self] in
                    guard let self = self, self.session != nil else { return }
                    let age = Date().timeIntervalSince(self.lastFrame ?? self.started)
                    if age > 8 {
                        let gotFrames = self.lastFrame != nil
                        logEvent(gotFrames ? "frames stopped for 8s" : "no frames within 8s of start")
                        self.endSession()
                        self.report("waiting", "等待 iPad 画面：请检查数据线并解锁 iPad。")
                        if !gotFrames { DispatchQueue.main.async { self.noFrames?() } }
                    }
                }
                self.watchdog = timer
                timer.resume()
            } catch {
                self.endSession()
                self.report("error", "连接失败：\(error.localizedDescription)")
            }
        }
    }
    private func endSession() {
        watchdog?.cancel(); watchdog = nil
        if let observer = errorObserver { NotificationCenter.default.removeObserver(observer); errorObserver = nil }
        if session != nil { DispatchQueue.main.async { self.sessionChanged?(nil) } }
        session?.stopRunning(); session = nil
        lastFrame = nil
    }
    func stop() { queue.async { self.endSession(); self.report("paused", "已停止共享") } }
    func shutdown() { queue.sync { self.endSession(); self.report("paused", "已退出共享") } }
    func captureOutput(_ output: AVCaptureOutput, didOutput buffer: CMSampleBuffer, from connection: AVCaptureConnection) {
        guard session != nil else { return }
        if lastFrame == nil { logEvent("first frame after \(String(format: "%.1f", Date().timeIntervalSince(started)))s") }
        lastFrame = Date()
        guard Date().timeIntervalSince(lastSaved) >= 1, let pixel = CMSampleBufferGetImageBuffer(buffer) else { return }
        lastSaved = Date()
        autoreleasepool {
            let width = CVPixelBufferGetWidth(pixel), height = CVPixelBufferGetHeight(pixel)
            do {
                // A static page is the common case; skip PNG encoding and the disk write for it.
                CVPixelBufferLockBaseAddress(pixel, .readOnly)
                let pixels = CVPixelBufferGetBaseAddress(pixel).map {
                    SHA256.hash(data: Data(bytesNoCopy: $0, count: CVPixelBufferGetBytesPerRow(pixel) * height, deallocator: .none))
                }
                CVPixelBufferUnlockBaseAddress(pixel, .readOnly)
                if let pixels = pixels, pixels == lastPixels {
                    try store.refresh(device: deviceName)
                } else {
                    let image = CIImage(cvPixelBuffer: pixel)
                    guard let cgImage = context.createCGImage(image, from: image.extent) else { return }
                    try store.save(cgImage, device: deviceName)
                    lastPixels = pixels
                }
                DispatchQueue.main.async {
                    self.changed?("sharing", "正在共享 · \(width) × \(height)")
                    self.frame?(width, height)
                }
            } catch {
                endSession()
                report("error", "无法更新共享画面：\(error.localizedDescription)")
            }
        }
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate {
    private let store: FrameStore
    private let engine: CaptureEngine
    private var window: NSWindow!
    private var statusItem: NSStatusItem!
    private var menuToggle: NSMenuItem!
    private var devices: [AVCaptureDevice] = []
    private let selector = NSPopUpButton(frame: .zero)
    private let toggle = NSButton(title: "开始共享", target: nil, action: nil)
    private let label = NSTextField(labelWithString: "连接 iPad 后，点击开始共享")
    private let preview = NSView()
    private let previewLayer = AVCaptureVideoPreviewLayer()
    private var fittedSize = (0, 0)
    private let empty = NSTextField(wrappingLabelWithString: "在 iPad 上写，电脑上直接看\n\n用数据线连接并解锁 iPad。\n首次出现提示时，在 iPad 上选择“信任此电脑”。")
    private var timer: Timer?
    private var desiredOn = false
    private var mode = "paused"
    private var nextRetry = Date.distantPast
    // Seen after iPad sleep/wake: the device stays listed but this process never gets another frame,
    // while a freshly launched copy reads it at once; plain retries never recovered, but resetting the
    // screen-capture device list did. So every retry after a lost stream resets first, and repeated
    // empty sessions fall back to restarting the app (with backoff while the iPad sleeps).
    private var failures = 0  // consecutive sessions that got no frame at all
    private var needsReset = false
    private let resumed = CommandLine.arguments.contains("--resume")
    private var preferredID: String? { UserDefaults.standard.string(forKey: "selectedDevice") }

    init(store: FrameStore) { self.store = store; self.engine = CaptureEngine(store: store); super.init() }
    func applicationDidFinishLaunching(_ notification: Notification) {
        makeWindow()
        makeMenu()
        engine.changed = { [weak self] mode, message in
            guard let self = self else { return }
            if !self.desiredOn && (mode == "sharing" || mode == "connecting" || mode == "waiting") { return }
            let wasCapturing = self.mode == "sharing" || self.mode == "connecting"
            self.mode = mode
            if mode == "waiting" { self.nextRetry = .distantPast; self.needsReset = wasCapturing }
            self.label.stringValue = message
            if mode != "sharing" { self.previewLayer.isHidden = true; self.empty.isHidden = false }
            if mode == "error" { self.desiredOn = false }
            self.updateControls()
        }
        engine.frame = { [weak self] width, height in
            guard let self = self, self.desiredOn else { return }
            if self.failures > 0 || self.resumed {
                UserDefaults.standard.set(0, forKey: "autoRestartCount")
            }
            self.failures = 0
            self.previewLayer.isHidden = false
            self.empty.isHidden = true
            self.fitWindow(width, height)
        }
        engine.sessionChanged = { [weak self] session in self?.previewLayer.session = session }
        engine.noFrames = { [weak self] in self?.failures += 1 }
        logEvent("app launched\(resumed ? " (automatic restart)" : "")")
        engine.stop()
        refreshDevices()
        timer = Timer.scheduledTimer(withTimeInterval: 2, repeats: true) { [weak self] _ in self?.refreshDevices() }
        // An automatic restart should not take focus away from whatever the learner is using.
        if resumed { window.orderFrontRegardless() } else { showWindow() }
        // After the first successful selection, opening the app starts the same device.
        if preferredID != nil {
            desiredOn = true; mode = "waiting"
            engine.waiting("等待上次选择的 iPad：请连接数据线并解锁。")
            updateControls()
        }
    }
    private func makeWindow() {
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 950, height: 730),
            styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = "手写共享"
        window.minSize = NSSize(width: 650, height: 450)
        window.center(); window.delegate = self; window.isReleasedWhenClosed = false
        let root = NSView(); window.contentView = root
        let title = NSTextField(labelWithString: "iPad 手写共享")
        title.font = .systemFont(ofSize: 23, weight: .semibold)
        let hint = NSTextField(labelWithString: "写完后在对话里说“看一下手写”。当前画面自动保存在这台 Mac 上。")
        hint.textColor = .secondaryLabelColor; hint.font = .systemFont(ofSize: 12)
        label.font = .systemFont(ofSize: 12); label.textColor = .secondaryLabelColor
        selector.target = self; selector.action = #selector(selectDevice)
        selector.setAccessibilityLabel("选择要共享屏幕的 iPad")
        toggle.target = self; toggle.action = #selector(toggleSharing); toggle.bezelStyle = .rounded
        toggle.controlSize = .large
        preview.wantsLayer = true; preview.layer?.backgroundColor = NSColor.controlBackgroundColor.cgColor
        preview.layer?.cornerRadius = 10; preview.layer?.masksToBounds = true
        previewLayer.videoGravity = .resizeAspect; previewLayer.isHidden = true
        previewLayer.frame = preview.bounds; previewLayer.autoresizingMask = [.layerWidthSizable, .layerHeightSizable]
        preview.layer?.addSublayer(previewLayer)
        empty.alignment = .center; empty.textColor = .secondaryLabelColor; empty.font = .systemFont(ofSize: 16)
        let row = NSStackView(views: [selector, toggle]); row.orientation = .horizontal; row.spacing = 12
        for view in [title, hint, row, label, preview, empty] { view.translatesAutoresizingMaskIntoConstraints = false; root.addSubview(view) }
        NSLayoutConstraint.activate([
            title.heightAnchor.constraint(equalToConstant: 30), hint.heightAnchor.constraint(equalToConstant: 18),
            row.heightAnchor.constraint(equalToConstant: 34), label.heightAnchor.constraint(equalToConstant: 18),
            title.topAnchor.constraint(equalTo: root.topAnchor, constant: 22), title.leadingAnchor.constraint(equalTo: root.leadingAnchor, constant: 24),
            hint.topAnchor.constraint(equalTo: title.bottomAnchor, constant: 8), hint.leadingAnchor.constraint(equalTo: title.leadingAnchor),
            row.topAnchor.constraint(equalTo: hint.bottomAnchor, constant: 18), row.leadingAnchor.constraint(equalTo: title.leadingAnchor),
            row.trailingAnchor.constraint(equalTo: root.trailingAnchor, constant: -24), selector.widthAnchor.constraint(greaterThanOrEqualToConstant: 260),
            toggle.widthAnchor.constraint(equalToConstant: 120),
            label.topAnchor.constraint(equalTo: row.bottomAnchor, constant: 10), label.leadingAnchor.constraint(equalTo: title.leadingAnchor),
            label.trailingAnchor.constraint(equalTo: row.trailingAnchor),
            preview.topAnchor.constraint(equalTo: label.bottomAnchor, constant: 16), preview.leadingAnchor.constraint(equalTo: root.leadingAnchor, constant: 20),
            preview.trailingAnchor.constraint(equalTo: root.trailingAnchor, constant: -20), preview.bottomAnchor.constraint(equalTo: root.bottomAnchor, constant: -20),
            empty.centerXAnchor.constraint(equalTo: preview.centerXAnchor), empty.centerYAnchor.constraint(equalTo: preview.centerYAnchor),
            empty.widthAnchor.constraint(lessThanOrEqualTo: preview.widthAnchor, constant: -40)
        ])
    }
    // Fit the window to the iPad's aspect ratio inside the visible screen. Runs only when the
    // frame size changes (first frame, rotation), so manual resizing afterwards is kept.
    private func fitWindow(_ width: Int, _ height: Int) {
        guard fittedSize != (width, height), width > 0, height > 0,
              let screen = window.screen ?? NSScreen.main, let content = window.contentView else { return }
        fittedSize = (width, height)
        let chrome = NSSize(width: content.bounds.width - preview.frame.width, height: content.bounds.height - preview.frame.height)
        let limit = window.contentRect(forFrameRect: screen.visibleFrame).size
        let scale = min((limit.width - chrome.width) / CGFloat(width), (limit.height - chrome.height) / CGFloat(height),
                        1 / screen.backingScaleFactor)
        let size = NSSize(width: (CGFloat(width) * scale).rounded() + chrome.width, height: (CGFloat(height) * scale).rounded() + chrome.height)
        var frame = window.frameRect(forContentRect: NSRect(origin: .zero, size: size))
        let visible = screen.visibleFrame
        frame.origin = NSPoint(x: visible.midX - frame.width / 2, y: visible.maxY - frame.height)
        window.setFrame(frame, display: true, animate: false)
    }
    private func makeMenu() {
        let mainMenu = NSMenu()
        let appItem = NSMenuItem(); mainMenu.addItem(appItem)
        let appMenu = NSMenu(); appItem.submenu = appMenu
        let quit = NSMenuItem(title: "退出手写共享", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appMenu.addItem(quit); NSApp.mainMenu = mainMenu
        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        let menu = NSMenu()
        menuToggle = NSMenuItem(title: "开始共享", action: #selector(toggleSharing), keyEquivalent: ""); menuToggle.target = self
        menu.addItem(menuToggle)
        let show = NSMenuItem(title: "显示手写画面", action: #selector(showWindow), keyEquivalent: ""); show.target = self; menu.addItem(show)
        menu.addItem(.separator())
        menu.addItem(NSMenuItem(title: "退出手写共享", action: #selector(NSApplication.terminate(_:)), keyEquivalent: ""))
        statusItem.menu = menu
        updateControls()
    }
    private func updateControls() {
        toggle.title = desiredOn ? "停止共享" : "开始共享"
        menuToggle?.title = toggle.title
        selector.isEnabled = !desiredOn
        statusItem?.button?.title = mode == "sharing" ? "✎ 共享中" : (desiredOn ? "✎ 等待" : "✎ 手写")
    }
    private func refreshDevices() {
        let fresh = captureDevices()
        let selectedID = (selector.selectedItem?.representedObject as? String) ?? preferredID
        let listChanged = fresh.map(\.uniqueID) != devices.map(\.uniqueID) || selector.numberOfItems == 0
        // Always keep the newest objects: a device can drop and return between polls with the same ID,
        // leaving a cached object that no longer delivers frames.
        devices = fresh
        if listChanged {
            logEvent("devices: \(devices.map { "\($0.localizedName) \($0.uniqueID)" })")
            selector.removeAllItems()
            if devices.isEmpty { selector.addItem(withTitle: "未发现 iPad · 请连接数据线并解锁") }
            else {
                selector.addItem(withTitle: "请选择你的 iPad（首次使用）")
                for device in devices {
                    selector.addItem(withTitle: device.localizedName)
                    selector.lastItem?.representedObject = device.uniqueID
                    if device.uniqueID == selectedID { selector.select(selector.lastItem) }
                }
            }
        }
        if desiredOn && mode == "waiting" && Date() >= nextRetry {
            if failures >= 3 && restartIfAllowed() {
                return
            } else if needsReset {
                needsReset = false
                let off = allowScreenCaptureDevices(false), on = allowScreenCaptureDevices(true)
                logEvent("reset screen capture devices (status \(off), \(on))")
                nextRetry = Date().addingTimeInterval(2)  // let the device list repopulate first
            } else if let id = preferredID, let device = devices.first(where: { $0.uniqueID == id }) {
                authorizeAndBegin(device)
            }
            else if preferredID == nil && !devices.isEmpty {
                desiredOn = false; mode = "paused"; label.stringValue = "已发现设备，请选择 iPad 并点击开始共享。"; updateControls()
            }
        }
    }
    // Waits 0, 30, then 60 s between automatic restarts, so a sleeping iPad costs at most one
    // background restart a minute; the count resets once frames arrive.
    private func restartIfAllowed() -> Bool {
        let count = UserDefaults.standard.integer(forKey: "autoRestartCount")
        let gap = Date().timeIntervalSince1970 - UserDefaults.standard.double(forKey: "lastAutoRestart")
        guard gap >= [0, 30, 60][min(count, 2)] else { return false }
        UserDefaults.standard.set(count + 1, forKey: "autoRestartCount")
        restart()
        return true
    }
    private func restart() {
        UserDefaults.standard.set(Date().timeIntervalSince1970, forKey: "lastAutoRestart")
        let relaunch = Process()
        relaunch.executableURL = URL(fileURLWithPath: "/bin/sh")
        // Wait until this process has exited so the new copy starts from a clean device state.
        relaunch.arguments = ["-c", "while kill -0 \"$1\" 2>/dev/null; do sleep 0.2; done; exec /usr/bin/open -g \"$2\" --args --resume",
                              "sh", String(getpid()), Bundle.main.bundlePath]
        do { try relaunch.run() } catch {
            logEvent("restart failed: \(error.localizedDescription)")
            failures = 0; nextRetry = Date(); return
        }
        logEvent("restarting app to recover capture")
        label.stringValue = "正在重新启动以恢复 iPad 画面…"
        NSApp.terminate(nil)
    }
    @objc private func selectDevice() { /* Selection is saved only when Start is explicitly pressed. */ }
    private func begin(_ device: AVCaptureDevice) {
        mode = "connecting"; label.stringValue = "正在连接 \(device.localizedName)…"; updateControls()
        engine.start(device)
    }
    @objc func toggleSharing() {
        if desiredOn { desiredOn = false; mode = "paused"; previewLayer.isHidden = true; empty.isHidden = false; engine.stop(); updateControls(); return }
        desiredOn = true; failures = 0
        guard !devices.isEmpty else {
            mode = "waiting"; engine.waiting("等待 iPad：请用数据线连接并解锁。"); updateControls(); return
        }
        guard let selectedID = selector.selectedItem?.representedObject as? String,
              let device = devices.first(where: { $0.uniqueID == selectedID }) else {
            desiredOn = false; mode = "paused"
            label.stringValue = "请先在下拉框选择你的 iPad，再开始共享。"
            updateControls(); return
        }
        UserDefaults.standard.set(device.uniqueID, forKey: "selectedDevice")
        authorizeAndBegin(device)
    }
    private func authorizeAndBegin(_ device: AVCaptureDevice) {
        switch AVCaptureDevice.authorizationStatus(for: .video) {
        case .denied, .restricted:
            desiredOn = false; mode = "error"
            label.stringValue = "请在系统设置 → 隐私与安全性 → 相机中允许“手写共享”，然后重试。"
            updateControls()
        case .notDetermined:
            mode = "permission"; label.stringValue = "首次使用：请在系统提示中允许读取连接设备的画面。"; updateControls()
            AVCaptureDevice.requestAccess(for: .video) { granted in
                DispatchQueue.main.async {
                    guard self.desiredOn else { return }
                    if granted { self.begin(device) }
                    else { self.desiredOn = false; self.mode = "error"; self.label.stringValue = "尚未获得画面访问权限。允许后可再次开始共享。"; self.updateControls() }
                }
            }
        default: begin(device)
        }
    }
    @objc func showWindow() { window.makeKeyAndOrderFront(nil); NSApp.activate(ignoringOtherApps: true) }
    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        showWindow(); if !desiredOn { toggleSharing() }; return true
    }
    func windowShouldClose(_ sender: NSWindow) -> Bool { if desiredOn { toggleSharing() }; return true }
    func applicationWillTerminate(_ notification: Notification) { timer?.invalidate(); engine.shutdown() }
}

if CommandLine.arguments.contains("--devices") {
    let devices = captureDevices().map { ["name": $0.localizedName, "type": $0.deviceType.rawValue, "muxed": String($0.hasMediaType(.muxed))] }
    let json = try JSONSerialization.data(withJSONObject: devices, options: [.prettyPrinted, .sortedKeys])
    print(String(data: json, encoding: .utf8)!)
} else if CommandLine.arguments.contains("--self-test") {
    let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    defer { try? FileManager.default.removeItem(at: directory) }
    let store = try FrameStore(directory)
    try store.state("paused", message: "test")
    let context = CIContext()
    let image = context.createCGImage(CIImage(color: .white).cropped(to: CGRect(x: 0, y: 0, width: 16, height: 24)), from: CGRect(x: 0, y: 0, width: 16, height: 24))!
    try store.save(image, device: "test")
    precondition(FileManager.default.fileExists(atPath: directory.appendingPathComponent("latest.png").path))
    precondition(store.sequence == 1)
    let png = try Data(contentsOf: directory.appendingPathComponent("latest.png"))
    try store.refresh(device: "test")
    let status = try JSONSerialization.jsonObject(with: Data(contentsOf: directory.appendingPathComponent("status.json"))) as! [String: Any]
    precondition(status["frame_sha256"] as? String == SHA256.hash(data: png).map { String(format: "%02x", $0) }.joined())
    try store.state("paused", message: "test")
    precondition(!FileManager.default.fileExists(atPath: directory.appendingPathComponent("latest.png").path))
    print("PASS: frame export and stop invalidation (synthetic image only)")
} else {
    let application = NSApplication.shared
    application.setActivationPolicy(.regular)
    let delegate = AppDelegate(store: try FrameStore(supportDirectory))
    application.delegate = delegate
    application.run()
}
