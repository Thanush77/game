// SPDX-License-Identifier: GPL-3.0-or-later
// The JSNOW stored-view engine as HALLOW's title player.
// It offers the same surface as Phase0PlayerController, so the library, the Telegram download and the save sync around it
// stay exactly as they are: HALLOW hands over a verified game folder and a save folder, and gets the save folder back on Exit.
// The engine itself is Experiments/JSNOWCells/Sources (Core, Normals, Prepare, App); the rules are the linked title host.
#if PC_HALLOW_UNIFIED_MAIN && JSNOW_PHASE0_NATIVE && JSNOW_STORED_VIEWS
import SwiftUI
import UIKit

final class StoredViewPlayerController: UIHostingController<RootView> {
    private let configuration: Phase0PlayerConfiguration
    private let game: Game

    init(configuration: Phase0PlayerConfiguration) {
        self.configuration = configuration
        // Prepared levels (God's Eye output) are kept per game package, outside backups; they can always be made again from the game's files.
        var work = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("HallowPreparedNative/StoredViews/" + String(configuration.packageSHA256.prefix(16)), isDirectory: true)
        try? FileManager.default.createDirectory(at: work, withIntermediateDirectories: true)
        var values = URLResourceValues(); values.isExcludedFromBackup = true
        try? work.setResourceValues(values)
        let game = Game(shipped: nil, content: configuration.contentDirectory, work: work, saves: configuration.saveDirectory)
        self.game = game
        let home = configuration.saveDirectory, done = configuration.onExit
        super.init(rootView: RootView(game: game, onExit: { done(home) }))
    }
    @MainActor required dynamic init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }

    /// True when the rules are not running, so the save files cannot change under the upload.
    var sessionQuiescent: Bool { game.quiet }
    var canContinueFromLibrary: Bool { !game.failed }
    func continueFromLibrary() { game.resume() }
    func invalidateAccount() { game.stop() }

    // HALLOW's automatic validation run drives its first player. This player has no automatic exercise and says so at once,
    // so that run reports a clear failure instead of waiting for a timeout.
    var automaticExerciseFinished: Bool { false }
    var validationFailure: String? { "the stored-view player has no automatic exercise" }
    var validationSaveFile: URL? { configuration.saveDirectory.appendingPathComponent("id1/\(RulesHost.slot).sav") }
    func exitFromValidation() { game.exit() }

    override var supportedInterfaceOrientations: UIInterfaceOrientationMask { .landscape }
    override var prefersStatusBarHidden: Bool { true }
    override var prefersHomeIndicatorAutoHidden: Bool { true }
}
#endif
