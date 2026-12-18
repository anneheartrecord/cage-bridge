import AppKit
let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let alert = NSAlert()
alert.messageText = "允许 Cage 调用 Mac 上的 " + CommandLine.arguments[1] + "？"
alert.informativeText = "使用本机账号，结果返回虚机。请核对工作目录和完整提示。"
let scroll = NSScrollView(frame: NSRect(x: 0, y: 0, width: 540, height: 250))
let view = NSTextView(frame: scroll.bounds)
view.isEditable = false
view.isVerticallyResizable = true
view.string = String(decoding: FileHandle.standardInput.readDataToEndOfFile(), as: UTF8.self)
scroll.documentView = view
scroll.hasVerticalScroller = true
alert.accessoryView = scroll
alert.addButton(withTitle:"拒绝")
alert.addButton(withTitle:"允许一次")
app.activate(ignoringOtherApps:true)
exit(alert.runModal() == .alertSecondButtonReturn ? 0 : 1)
