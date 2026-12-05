// SPDX-License-Identifier: GPL-2.0-or-later
#if PC_JIT_FREE_BRIDGE
import Foundation
import CryptoKit
import RuntimeCore
import Darwin

// Owns the native input buffers used to construct guest process data. These
// are never executable host pages. Windows heaps/threads and graphics remain
// separate work; this context is not a replacement for the gameplay backend.
final class JitFreeWineProcessContext {
    private final class Buffer<T> {
        let pointer: UnsafeMutablePointer<T>
        let count: Int
        init(_ values: [T]) {
            count=values.count; pointer = .allocate(capacity:max(1,count))
            if count>0 { pointer.initialize(from:values,count:count) }
        }
        deinit { if count>0 { pointer.deinitialize(count:count) }; pointer.deallocate() }
    }
    static let resources: [(name:String,type:UInt32,id:UInt32,hash:String)] = [
        ("locale.nls",0,0,"868e5d3a3f115c2649706f566f9741aa3e2c6927c10b3f07d5e4c76b0e403115"),
        ("sortdefault.nls",9,0,"2e58e6165d423c8764af40ebd30a9567e4ca710e230f93817e36df7bed3fd433"),
        ("l_intl.nls",10,0,"ad190cb85aa387d3d92a9d97ff254e20bf982a2ea9c11c2cad651ba0f8d20584"),
        ("c_1252.nls",11,1252,"e2634ee32da7977d762d2d45be2053309ee718572a7d8bb0034180dc1b0b6b76"),
        ("c_437.nls",11,437,"04d741575060dfcd57d8650f70e65db154944bae95e8dfbe058fadee639e21d0"),
        ("c_20127.nls",11,20127,"951a19ce0d3c785d12ea94cb28ce5c2c096d302e35b3fb3e8b35248a006435ba"),
        ("normnfc.nls",12,1,"d89888aee9e19d046d3d13aa5d385b81e86655285ce04cb7d4e6cb27132b7c0a")
    ]
    private let path: Buffer<UInt16>, command: Buffer<UInt16>, directory: Buffer<UInt16>, environment: Buffer<UInt16>
    private let names: [Buffer<CChar>], namePointers: Buffer<UnsafePointer<CChar>?>
    private let nlsBytes: [Buffer<UInt8>], nlsDescriptors: Buffer<PCJitFreeNlsData>
    private var rootFD: Int32 = -1
    private var gameRootFD: Int32 = -1
    var config: PCJitFreeProcessConfig

    init(moduleNames: [String], imagePath: String, commandLine: String,
         currentDirectory: String, environmentStrings: [String], nlsFolder: URL, fileRoot: URL? = nil,
         gameFileRoot: URL? = nil) throws {
        path=Buffer(Array(imagePath.utf16)); command=Buffer(Array(commandLine.utf16))
        directory=Buffer(Array(currentDirectory.utf16))
        guard environmentStrings.allSatisfy({ !$0.isEmpty && !$0.contains("\0") }) else {
            throw RuntimeFailure("INTERPRETER","ENVIRONMENT_STRING","process-context","Windows environment data is invalid.")
        }
        let environmentText=environmentStrings.isEmpty ? "\0\0" : environmentStrings.joined(separator:"\0")+"\0\0"
        environment=Buffer(Array(environmentText.utf16))
        names=try moduleNames.map { name in Buffer(Array(try PEInterpreterModules.normalizedName(name).utf8CString)) }
        namePointers=Buffer(names.map { UnsafePointer($0.pointer) })
        var owned=[Buffer<UInt8>](), descriptors=[PCJitFreeNlsData]()
        for resource in Self.resources {
            let data=try Data(contentsOf:nlsFolder.appendingPathComponent(resource.name))
            guard SHA256.hash(data:data).map({ String(format:"%02x",$0) }).joined()==resource.hash else {
                throw RuntimeFailure("INTERPRETER","NLS_HASH","process-context","Wine language files differ from the reviewed build.")
            }
            let buffer=Buffer(Array(data)); owned.append(buffer)
            descriptors.append(PCJitFreeNlsData(type:resource.type,id:resource.id,bytes:UnsafePointer(buffer.pointer),length:buffer.count))
        }
        nlsBytes=owned; nlsDescriptors=Buffer(descriptors)
        config=PCJitFreeProcessConfig(image_path:UnsafePointer(path.pointer),command_line:UnsafePointer(command.pointer),
            current_directory:UnsafePointer(directory.pointer),environment:UnsafePointer(environment.pointer),
            image_path_chars:path.count,command_line_chars:command.count,current_directory_chars:directory.count,
            environment_chars:environment.count,module_names:UnsafePointer(namePointers.pointer),module_name_count:names.count,
            nls:UnsafePointer(nlsDescriptors.pointer),nls_count:nlsDescriptors.count,locale_id:0x409,
            private_memory_limit_bytes:0,
            bootstrap_after_module:0,bootstrap_entry:0,file_access_enabled:0,file_root_fd:-1,
            metal_bridge:nil,metal_module_base:0,metal_dynamic_binding:0,metal_library_fd:-1,unix_dispatcher_rva:0,
            thread_start_thunk:0,thread_tls_slots:0,execution_timeout_ms:0,
            native_call_limit:0,
            wine_loader_entry:0,wine_user_thread_entry:0,wine_main_file_size:0,api_set_schema:nil,api_set_schema_bytes:0,
            wine_callback_entry:0,wine_exception_entry:0,user_screen_width:0,user_screen_height:0,user_screen_dpi:0,
            observe_main_entry:0,native_memory:nil,api_backing_updates:0,winsock_bridge:nil,winsock_library_fd:-1,crypt32_bridge:nil,crypt32_library_fd:-1,opengl_bridge:nil,opengl_library_fd:-1,game_file_access_enabled:0,game_file_root_fd:-1,
            keyboard:PCJitFreeKeyboardProvider(context:nil,read_async_key:nil))
        if let fileRoot {
            rootFD=fileRoot.withUnsafeFileSystemRepresentation { path in
                guard let path else { return -1 }
                return Darwin.open(path,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC)
            }
            guard rootFD>=0 else {
                throw RuntimeFailure("INTERPRETER","FILE_ROOT","process-context","The local asset folder could not be opened.")
            }
            config.file_access_enabled=1;config.file_root_fd=rootFD
        }
        if let gameFileRoot {
            guard rootFD>=0 else {
                throw RuntimeFailure("INTERPRETER","FILE_ROOT","process-context","The Windows root must be supplied before mounting game files.")
            }
            gameRootFD=gameFileRoot.withUnsafeFileSystemRepresentation { path in
                guard let path else { return -1 }
                return Darwin.open(path,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC)
            }
            guard gameRootFD>=0 else {
                Darwin.close(rootFD);rootFD = -1
                throw RuntimeFailure("INTERPRETER","GAME_FILE_ROOT","process-context","The local game folder could not be opened.")
            }
            config.game_file_access_enabled=1;config.game_file_root_fd=gameRootFD
        }
    }
    deinit {
        if rootFD>=0 { Darwin.close(rootFD) }
        if gameRootFD>=0 { Darwin.close(gameRootFD) }
    }
}
#endif
