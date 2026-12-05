// SPDX-License-Identifier: GPL-3.0-or-later
#if PC_HALLOW_UNIFIED_MAIN
import SwiftUI
import UniformTypeIdentifiers

struct HallowUploadView:View {
    @ObservedObject var uploader:HallowNativeUpload
    let start:(URL)->Void
    @Environment(\.dismiss) private var dismiss
    @State private var choosing=false
    @State private var forget=false
    @State private var pickerError:String?
    var body:some View {
        NavigationStack {
            Form {
                Section {
                    Text(uploader.status)
                    if let pickerError {Text(pickerError).foregroundStyle(.secondary)}
                    if uploader.totalBytes>0 {
                        ProgressView(value:Double(uploader.confirmedBytes),total:Double(uploader.totalBytes))
                        Text("\(bytes(uploader.confirmedBytes)) confirmed of \(bytes(uploader.totalBytes))")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                    if !uploader.currentFile.isEmpty {Text(uploader.currentFile).font(.caption).lineLimit(2)}
                }
                Section {
                    Button(uploader.hasPending ? "Choose folder to resume":"Choose game folder") {choosing=true}
                        .disabled(uploader.running)
                    if uploader.running {Button("Pause after current part") {uploader.pauseAfterPart()}}
                    if uploader.hasPending && !uploader.running {Button("Forget upload progress",role:.destructive) {forget=true}}
                } footer: {
                    Text("Keep HALLOW open while uploading. Your original files are kept. Confirmed uploads appear in your library.")
                }
            }.navigationTitle("Upload game")
                .toolbar {ToolbarItem(placement:.topBarTrailing) {Button("Done") {dismiss()}.disabled(uploader.running)}}
                .interactiveDismissDisabled(uploader.running)
                .fileImporter(isPresented:$choosing,allowedContentTypes:[.folder],allowsMultipleSelection:false) {result in
                    switch result {
                    case .success(let urls):if let url=urls.first {pickerError=nil;start(url)}
                    case .failure:pickerError="The folder could not be opened. Please choose it again."
                    }
                }
                .confirmationDialog("Forget this upload's local progress?",isPresented:$forget,titleVisibility:.visible) {
                    Button("Forget progress",role:.destructive) {
                        Task {
                            do {try await uploader.forgetPending();pickerError=nil}
                            catch {pickerError="Connect the Telegram account that started this upload to clear its progress."}
                        }
                    }
                } message: {Text("Your original folder and files already sent to Telegram will be kept.")}
        }
    }
    private func bytes(_ count:Int64)->String {ByteCountFormatter.string(fromByteCount:count,countStyle:.file)}
}
#endif
