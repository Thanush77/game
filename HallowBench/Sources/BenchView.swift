// Full-screen Metal view with a text overlay showing live numbers,
// a start screen (Quick test / Heat test) and a Share button for the results.
import SwiftUI
import MetalKit

struct BenchView: UIViewRepresentable {
    func makeCoordinator() -> BenchRunner { BenchRunner() }

    func makeUIView(context: Context) -> UIView {
        let container = UIView()
        container.backgroundColor = .black
        let runner = context.coordinator
        let mtk = MTKView(frame: .zero, device: MTLCreateSystemDefaultDevice())
        mtk.translatesAutoresizingMaskIntoConstraints = false
        container.addSubview(mtk)

        let label = UILabel()
        label.translatesAutoresizingMaskIntoConstraints = false
        label.numberOfLines = 0
        label.font = .monospacedSystemFont(ofSize: 12, weight: .regular)
        label.textColor = .green
        label.backgroundColor = UIColor.black.withAlphaComponent(0.55)
        container.addSubview(label)

        func makeButton(_ title: String) -> UIButton {
            var config = UIButton.Configuration.filled()
            config.title = title
            config.cornerStyle = .medium
            let b = UIButton(configuration: config)
            b.translatesAutoresizingMaskIntoConstraints = false
            return b
        }
        let quick = makeButton("Quick test (about 5 min)")
        let heat = makeButton("Heat test (about 1 hour)")
        let share = makeButton("Share results")
        share.isHidden = true
        let buttons = UIStackView(arrangedSubviews: [quick, heat, share])
        buttons.translatesAutoresizingMaskIntoConstraints = false
        buttons.axis = .horizontal
        buttons.spacing = 12
        container.addSubview(buttons)

        quick.addAction(UIAction { _ in
            quick.isHidden = true; heat.isHidden = true
            runner.run(governorMinutes: 2)
        }, for: .touchUpInside)
        heat.addAction(UIAction { _ in
            quick.isHidden = true; heat.isHidden = true
            runner.run(governorMinutes: 30)
        }, for: .touchUpInside)
        share.addAction(UIAction { [weak container] _ in
            guard let container else { return }
            let files = [runner.resultURL, runner.logURL].filter { FileManager.default.fileExists(atPath: $0.path) }
            let sheet = UIActivityViewController(activityItems: files, applicationActivities: nil)
            sheet.popoverPresentationController?.sourceView = share
            var top = container.window?.rootViewController
            while let presented = top?.presentedViewController { top = presented }
            top?.present(sheet, animated: true)
        }, for: .touchUpInside)
        runner.onStarted = { quick.isHidden = true; heat.isHidden = true }
        runner.onFinished = { share.isHidden = false }

        NSLayoutConstraint.activate([
            mtk.leadingAnchor.constraint(equalTo: container.leadingAnchor),
            mtk.trailingAnchor.constraint(equalTo: container.trailingAnchor),
            mtk.topAnchor.constraint(equalTo: container.topAnchor),
            mtk.bottomAnchor.constraint(equalTo: container.bottomAnchor),
            label.leadingAnchor.constraint(equalTo: container.safeAreaLayoutGuide.leadingAnchor, constant: 12),
            label.trailingAnchor.constraint(lessThanOrEqualTo: container.safeAreaLayoutGuide.trailingAnchor, constant: -12),
            label.topAnchor.constraint(equalTo: container.topAnchor, constant: 12),
            buttons.leadingAnchor.constraint(equalTo: container.safeAreaLayoutGuide.leadingAnchor, constant: 12),
            buttons.bottomAnchor.constraint(equalTo: container.safeAreaLayoutGuide.bottomAnchor, constant: -12),
        ])
        runner.start(view: mtk, label: label)
        return container
    }

    func updateUIView(_ uiView: UIView, context: Context) {}
}
