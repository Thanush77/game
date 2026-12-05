// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JIT_FREE_METAL_BRIDGE_H
#define PC_JIT_FREE_METAL_BRIDGE_H
#include <stddef.h>
#include <stdint.h>
#define PC_JF_METAL_MAX_STRING_BYTES 4096u

typedef struct PCJitFreeMetalBridge PCJitFreeMetalBridge;

// AMD64 WMTLayerProps, pack(8). Only opaque handles enter/leave the guest.
typedef struct {
    uint64_t device;
    double contents_scale, drawable_width, drawable_height;
    uint8_t opaque, display_sync_enabled, framebuffer_only, padding;
    uint32_t pixel_format;
} PCJitFreeMetalLayerProps;
// A separate signed UIKit adapter: guest HWNDs never reach native Wine.
// create transfers independent +1 NSObject references for view AND layer.
// Failure transfers nothing. detach removes the view without releasing either
// reference; the ordinary provider's retain/release manages their lifetime.
typedef struct {
    void *context;
    int32_t (*create)(void *, uint64_t device, uint32_t width, uint32_t height,
                      uint64_t *view, uint64_t *layer);
    int32_t (*detach)(void *, uint64_t view);
    int32_t (*properties)(void *, uint64_t layer, int write,
                          PCJitFreeMetalLayerProps *);
} PCJitFreeMetalSurfaceProvider;
typedef int (*PCJitFreeMetalWindowQuery)(void *, uint64_t hwnd, uint32_t *, uint32_t *);
int pc_jf_metal_enable_window_surfaces(PCJitFreeMetalBridge *, const PCJitFreeMetalSurfaceProvider *);
// Bind to this process's owned USER table. Peers do not inherit a resolver.
int pc_jf_metal_bind_windows(PCJitFreeMetalBridge *, void *, PCJitFreeMetalWindowQuery);

#define PC_JF_METAL_MODULE_TOKEN 0x5043474d4554414cULL
enum { PC_JF_METAL_READ = 1, PC_JF_METAL_WRITE = 2 };
#ifdef PC_JF_METAL_GAME_HANDLES
// Actual GTA startup exhausted8192slots while allocating original geometry
// buffers. This raises bounded ownership metadata, not GPU memory admission.
#define PC_JF_METAL_HANDLE_LIMIT 16384
#define PC_JF_METAL_REFERENCE_LIMIT 4096
#elif defined(PC_JF_METAL_LARGE_HANDLES)
#define PC_JF_METAL_HANDLE_LIMIT 8192
#define PC_JF_METAL_REFERENCE_LIMIT 4096
#elif defined(PC_JF_METAL_EXTENDED_HANDLES)
#define PC_JF_METAL_HANDLE_LIMIT 1024
#else
#define PC_JF_METAL_HANDLE_LIMIT 128
#endif
#ifndef PC_JF_METAL_REFERENCE_LIMIT
#define PC_JF_METAL_REFERENCE_LIMIT 64
#endif
enum { PC_JF_METAL_MAX_HANDLES = PC_JF_METAL_HANDLE_LIMIT, PC_JF_METAL_MAX_REFERENCES = PC_JF_METAL_REFERENCE_LIMIT,
       PC_JF_METAL_MAX_GUEST_CALLS = 4096,
       PC_JF_METAL_MAX_COMMAND_BUFFERS = 8, PC_JF_METAL_MAX_STATUS_POLLS = 3000,
       PC_JF_METAL_DXMT_COMMAND_BUFFERS = 32,
       PC_JF_METAL_MAX_CLEAR_DIMENSION = 256,
       PC_JF_METAL_MAX_LIBRARY_BYTES = 16*1024*1024,
       PC_JF_METAL_MAX_LIBRARY_DATA_BYTES = 32*1024*1024,
       PC_JF_METAL_MAX_BUFFER_BYTES = 1024*1024,
       PC_JF_METAL_MAX_BUFFER_DATA_BYTES = 16*1024*1024,
       PC_JF_METAL_MAX_FUNCTION_NAME_BYTES = 1024 };

// Exact AMD64 DXMT descriptor layouts. The packed texture word contains
// type/mipmap count/sample count/usage in successive little-endian bytes.
// These structures are ordinary copied data, never guest/native pointers.
typedef struct {
    uint32_t pixel_format, width, height, depth, array_length, layout;
    uint64_t options;
    uint32_t reserved, mach_port;
    uint64_t gpu_resource_id;
} PCJitFreeMetalTextureInfo;
// Exact pack(8) AMD64 unixcall_mtltexture_newtextureview. Output is opaque.
typedef struct {
    uint64_t texture;
    uint32_t pixel_format,texture_type;
    uint16_t level_start,level_count,slice_start,slice_count;
    uint8_t swizzle[4],padding[4];
    uint64_t result,gpu_resource_id;
} PCJitFreeMetalTextureViewInfo;
// A next-drawable success transfers independent +1 drawable and texture
// references. Nil availability transfers neither. All inputs are checked native
// identities, never guest pointers. The bridge models guest autorelease pools.
typedef struct {
    void *context;
    int32_t (*next)(void *, uint64_t layer, uint64_t *drawable, uint64_t *texture,
                    PCJitFreeMetalTextureInfo *);
    int32_t (*present)(void *, uint64_t command, uint64_t drawable, double minimum_duration);
} PCJitFreeMetalPresentationProvider;
int pc_jf_metal_enable_presentation(PCJitFreeMetalBridge *, const PCJitFreeMetalPresentationProvider *);
// Logical guest pools can own autoreleased command objects without a window
// or drawable provider. They never create a cross-thread NSAutoreleasePool.
int pc_jf_metal_enable_autorelease_pools(PCJitFreeMetalBridge *);
// Called only by the serialized scheduler. Logical pools belong to guest TEBs,
// not the native worker thread that happens to execute them.
void pc_jf_metal_set_thread(PCJitFreeMetalBridge *, uint64_t guest_teb);
uint32_t pc_jf_metal_drain_thread(PCJitFreeMetalBridge *, uint64_t guest_teb);
// Validated D3D texture payload estimate (not Metal's device-specific allocation
// size). Rejects unsupported layouts/overflow; native provider decides hardware
// format support. Production-sized creation is an explicit build opt-in.
uint64_t pc_jf_metal_texture_payload_bytes(const PCJitFreeMetalTextureInfo *);
// AMD64 WMTBufferInfo. memory is a guest address on input. A native contents
// pointer is never published in this field by the interpreted adapter.
typedef struct {
    uint64_t length, options, memory, gpu_address;
} PCJitFreeMetalBufferInfo;
typedef struct {
    uint64_t texture;
    uint32_t load_action, store_action;
    uint16_t level, slice;
    uint32_t depth_plane;
    double clear_color[4];
    uint64_t resolve_texture;
    uint16_t resolve_level, resolve_slice;
    uint32_t resolve_depth_plane;
} PCJitFreeMetalColorAttachmentInfo;
typedef struct {
    uint64_t texture;
    uint32_t load_action, store_action;
    uint16_t level, slice;
    uint32_t depth_plane;
    float clear_depth;
    uint32_t padding;
} PCJitFreeMetalDepthAttachmentInfo;
typedef struct {
    uint64_t texture;
    uint32_t load_action, store_action;
    uint16_t level, slice;
    uint32_t depth_plane;
    uint8_t clear_stencil, padding[7];
} PCJitFreeMetalStencilAttachmentInfo;
typedef struct {
    PCJitFreeMetalColorAttachmentInfo colors[8];
    PCJitFreeMetalDepthAttachmentInfo depth;
    PCJitFreeMetalStencilAttachmentInfo stencil;
    uint8_t default_raster_sample_count, padding;
    uint16_t render_target_array_length;
    uint32_t render_target_height, render_target_width, padding2;
    uint64_t visibility_buffer;
} PCJitFreeMetalRenderPassInfo;

// Exact pack(8) AMD64 WMTComputePipelineInfo. Flags are bytes, rather than
// native C bools, so hostile encodings can be validated before conversion.
// Initial pipeline support forbids binary archives and archive-miss options.
typedef struct {
    uint64_t compute_function, binary_archives_for_lookup;
    uint64_t binary_archive_for_serialization;
    uint8_t num_binary_archives_for_lookup, fail_on_binary_archive_miss;
    uint8_t padding, tgsize_is_multiple_of_sgwidth;
    uint32_t immutable_buffers;
} PCJitFreeMetalComputePipelineInfo;

// Exact AMD64 WMTColorAttachmentBlendInfo and WMTRenderPipelineInfo layouts.
// The original initializer leaves both padding spans unspecified. The bridge
// copies every semantic field, validates it, and zeroes native padding.
typedef struct {
    uint32_t pixel_format;
    uint8_t rgb_blend_operation, alpha_blend_operation;
    uint8_t src_rgb_blend_factor, dst_rgb_blend_factor;
    uint8_t src_alpha_blend_factor, dst_alpha_blend_factor;
    uint8_t write_mask, blending_enabled;
} PCJitFreeMetalColorBlendInfo;
typedef struct {
    PCJitFreeMetalColorBlendInfo colors[8];
    uint8_t alpha_to_coverage_enabled, logic_operation_enabled, logic_operation;
    uint8_t rasterization_enabled, raster_sample_count, padding_before_formats[3];
    uint32_t depth_pixel_format, stencil_pixel_format;
    uint64_t vertex_function, fragment_function;
    uint32_t immutable_vertex_buffers, immutable_fragment_buffers;
    uint32_t input_primitive_topology;
    uint8_t tessellation_partition_mode, max_tessellation_factor;
    uint8_t tessellation_output_winding_order, tessellation_factor_step;
    uint64_t binary_archive_for_serialization, binary_archives_for_lookup;
    uint8_t num_binary_archives_for_lookup, fail_on_binary_archive_miss;
    uint8_t padding[6];
} PCJitFreeMetalRenderPipelineInfo;

// Genuine AMD64 WMTDepthStencilInfo has sixteen byte fields and no padding.
// Disabled faces have unspecified payload in DXMT; only enabled faces use it.
typedef struct {
    uint8_t enabled, depth_stencil_pass_op, stencil_fail_op, depth_fail_op;
    uint8_t stencil_compare_function, write_mask, read_mask;
} PCJitFreeMetalStencilInfo;
typedef struct {
    uint8_t depth_compare_function, depth_write_enabled;
    PCJitFreeMetalStencilInfo front_stencil, back_stencil;
} PCJitFreeMetalDepthStencilInfo;
// Pinned AMD64 WMTSamplerInfo: byte enums/booleans, two floats and an
// output-only GPU resource identifier. No native pointer is exposed.
typedef struct {
    uint8_t min_filter,mag_filter,mip_filter,r_address_mode,s_address_mode,t_address_mode;
    uint8_t border_color,compare_function;
    float lod_min_clamp,lod_max_clamp;
    uint32_t max_anisotropy;
    uint8_t normalized_coordinates,lod_average,support_argument_buffers,padding;
    uint64_t gpu_resource_id;
} PCJitFreeMetalSamplerInfo;

// Trusted, signed native provider. It accepts only the genuine DXMT Unix ABI:
// 0 retain, 1 release, 2 NSArray_object, 3 NSArray_count, 4 MTLCopyAllDevices.
// Its arguments contain native object handles and NEVER guest addresses.
// A successful copy returns an owned immutable NSArray; array_object returns
// a borrowed device. Failure must not transfer ownership. Provider context
// must remain alive until the bridge is destroyed. No success substitutes.
// An explicitly enabled command-submission diagnostic additionally allows
// 9 newCommandQueue, 11 commandBuffer, 12 commit and 14 status. Queue creation
// transfers the original owned +1. Provider 11 MUST retain the original
// autoreleased buffer BEFORE its native autorelease pool drains and transfer
// that +1 on success. The bridge adopts it as the diagnostic's initial guest
// ownership, permitting one release even though upstream 11 is borrowed.
// Provider-owned queue/buffer references remain independent of guest parents.
// Clear-rendering opt-in additionally allows 21 newTexture, 32 render encoder,
// and 33 endEncoding. Provider 32 transfers a retained +1 before its pool drains.
// Failure transfers no reference. No wait, guest callback or arbitrary shader.
// Compute-pipeline opt-in allows 29 with a 32-byte {device, info, error, pipeline}
// block. info points only to a native descriptor snapshot, containing a native
// function from the same device. A successful factory transfers its pipeline
// +1 and an independently retained NSError +1, including native compilation
// failures represented as nil pipeline plus error. A nonzero provider status
// transfers neither reference. Provider must retain borrowed NSError before
// its native autorelease pool drains, as for library factory 25.
// Render-pipeline opt-in allows 34 with the same 32-byte outer block and
// ownership contract, using a validated 168-byte native descriptor snapshot.
// Vertex and optional fragment functions belong to the checked native device;
// no guest pointer, archive, linked function or vertex descriptor crosses.
typedef struct {
    void *context;
    int32_t (*call)(void *, uint32_t code, void *arguments, size_t bytes);
    // Optional native evidence only. Called after genuine command status 4,
    // with a retained checked Shared RGBA8 texture and a bounded native buffer.
    // Never callable by a guest; no pointer from it is returned to the guest.
    int32_t (*read_texture)(void *, uint64_t native_texture, uint32_t width,
                            uint32_t height, void *rgba, size_t bytes);
} PCJitFreeMetalProvider;

// Copy callbacks return zero on success, otherwise the interpreter error.
// access validates the full ordinary guest range with READ/WRITE permissions.
// Callbacks run synchronously on the sole serialized guest execution thread.
typedef struct {
    void *context;
    int (*access)(void *, uint64_t address, size_t bytes, uint32_t permission);
    int32_t (*read)(void *, uint64_t address, void *destination, size_t bytes);
    int32_t (*write)(void *, uint64_t address, const void *source, size_t bytes);
} PCJitFreeMetalGuestMemory;

// Persistent process-owned mapping provider, never a stack call context.
// map borrows page-aligned Metal-owned storage and returns a distinct RW guest
// VA, not an object handle or native pointer. Failure publishes no mapping.
// unmap must finish before the bridge releases its storage lease. Callbacks
// return NTSTATUS; they never free native storage. GPU ordering remains the
// guest's responsibility. Peers MUST bind their own address-space provider.
typedef struct {
    void *context;
    uint32_t (*map)(void *, void *storage, size_t length, uint64_t *guest_address);
    uint32_t (*unmap)(void *, uint64_t guest_address, size_t length);
} PCJitFreeMetalSharedMemory;
int pc_jf_metal_bind_shared_memory(PCJitFreeMetalBridge *, const PCJitFreeMetalSharedMemory *);
// Explicit opt-in bounds: max 64 MiB each / 256 MiB live. Defaults remain
// 1 MiB / 16 MiB. No fixed giant allocation; allocate on actual requests.
int pc_jf_metal_set_buffer_budget(PCJitFreeMetalBridge *, size_t per_buffer, size_t total);
// Before destroying a process address space, detach all buffer maps. On
// failure the mapping/provider/storage lease survive for a cleanup retry.
uint32_t pc_jf_metal_detach_shared_memory(PCJitFreeMetalBridge *);
// A copied address space has RW shadows rather than direct aliases. Opt in
// before the first call: updates write the shadow and commit uploads it.
int pc_jf_metal_enable_copied_buffers(PCJitFreeMetalBridge *);
// Read-only ownership inventory; no native pointers leave the bridge. A
// mapping is the address-space provider's identity, not an MTLBuffer pointer.
typedef struct {
    uint64_t handle, source, mapping, length;
    uint32_t references, internal_references;
} PCJitFreeMetalBufferState;
uint32_t pc_jf_metal_buffer_states(const PCJitFreeMetalBridge *,
    PCJitFreeMetalBufferState *, size_t capacity, size_t *count);
// Copied-blit destinations retained by an exact command. No GPU completion
// is inferred from this inventory. Completion publishes through calls 13/14.
typedef struct {
    uint64_t command, buffer, source, mapping, offset, length;
    uint32_t committed;
} PCJitFreeMetalWritebackState;
uint32_t pc_jf_metal_writeback_states(const PCJitFreeMetalBridge *,
    PCJitFreeMetalWritebackState *, size_t capacity, size_t *count);

typedef struct {
    uint32_t total_calls, native_calls;
    uint32_t copy_calls, array_count_calls, array_item_calls, compiler_hint_calls;
    uint32_t retain_calls, release_calls;
    uint32_t rejected_handles, rejected_codes, rejected_pointers;
    uint32_t provider_failures, live_handles, peak_handles;
    uint32_t handle_capacity, handle_capacity_failures;
    uint32_t reference_limit, reference_limit_failures;
    uint64_t registry_storage_bytes;
    uint32_t cleanup_count, cleanup_failures;
    uint64_t native_references;
    uint32_t queue_create_calls, command_buffer_calls, commit_calls, status_calls;
    uint32_t queue_budget_failures, last_command_buffer_status;
    uint32_t texture_create_calls, render_encoder_calls, end_encoding_calls;
    uint32_t clear_readback_calls, clear_readback_failures;
    uint32_t dispatch_data_calls, library_create_calls, function_create_calls;
    uint32_t native_library_errors;
    uint64_t library_data_bytes;
    uint32_t compute_pipeline_create_calls, native_compute_pipeline_errors;
    uint32_t depth_stencil_create_calls;
    uint32_t render_pipeline_create_calls, native_render_pipeline_errors;
    uint32_t sampler_create_calls;
    uint32_t buffer_create_calls, buffer_upload_calls;
    uint64_t buffer_data_bytes, buffer_uploaded_bytes;
    uint32_t shared_event_create_calls, shared_event_value_calls, signal_event_calls;
    uint32_t window_surface_create_calls, window_surface_detach_calls, layer_property_calls;
    uint32_t render_command_batches, blit_encoder_calls, blit_command_batches,wait_event_calls;
    uint32_t pools_created, pools_drained, drawable_calls, drawable_nil_calls;
    uint32_t present_calls, unpresented_drawables_drained;
} PCJitFreeMetalStats;

// At most128 live objects by default (1024 extended,8192 explicit large build),
// and64 references per object (4096 in the explicit large build). Storage sized
// to requested limit. These bounds never substitute successful native calls.
// Object identity is preserved. Handles are opaque and not reused, including
// across bridge instances. A borrowed device is anchored by its source array;
// explicit guest retain/release tracks additional native ownership. Releasing
// a borrowed reference without a matching retain fails. When its last array
// dies, a device without an explicit guest reference becomes invalid.
PCJitFreeMetalBridge *pc_jf_metal_create(const PCJitFreeMetalProvider *,
                                        uint64_t module_token, uint32_t maximum_handles);
// Independent empty object table with the same provider and enabled features.
// No guest handles, native references, snapshots or counters are inherited.
// The provider context remains borrowed and must outlive all peers; callbacks
// across peers are serialized by their owning runtime session.
PCJitFreeMetalBridge *pc_jf_metal_create_peer(const PCJitFreeMetalBridge *);
// Opt in before the first guest call; returns 1 exactly once, otherwise 0.
// Each queue's original maxCommandBufferCount must be 1...8. At most that many
// buffers may ever be created from that diagnostic queue, without recycling
// released capacity; this prevents a native capacity wait. Each buffer allows
// 3000 nonblocking status attempts. Commit is attempted at most once, and status
// requires a successful commit. Real Metal status 0...5 is returned unchanged;
// only 4 means completion, while 5 reports an actual native command error.
int pc_jf_metal_enable_command_submission(PCJitFreeMetalBridge *);
// Original DXMT's command queue requests 32 buffers. Separate one-shot opt-in
// before guest calls allows that capacity and a long-lived queue. The original
// native factory enforces the in-flight limit, including its documented wait
// until GPU completion frees a buffer. Bridge handles remain bounded; no
// fabricated completion or lifetime frame-count cutoff is applied.
int pc_jf_metal_enable_dxmt_queues(PCJitFreeMetalBridge *);
// Before guest calls, also enables command submission. One single-use clear
// pass per command buffer and texture, RGBA8 2D Shared <=256x256, no other
// attachment, resolve, draw, buffer, shader, CPU mapping or guest callback.
int pc_jf_metal_enable_clear_rendering(PCJitFreeMetalBridge *);
// Independent opt-in before the first guest call, one-shot. Allows
// genuine scalar device queries: 5 working-set budget, 6 allocated bytes,
// 49 GPU family, 50 BC support, 51 sample-count support, 52 unified memory,
// 125 registry ID. Device handles stay opaque; boolean returns must be 0/1.
// Also permits the genuine device compilation hint (87): checked uint64 bool,
// 16-byte readable input and no guest output. The provider invokes the public
// macOS selector; iOS skips it exactly as the original Unix implementation.
// Does not enable command submission, rendering or object factories.
int pc_jf_metal_enable_device_properties(PCJitFreeMetalBridge *);
// Independent, one-shot opt-in before guest calls: immutable byte snapshots
// (114), genuine Metal library loading (25), and function lookup (26). Bytes
// and UTF-8 names are copied from checked guest memory; native objects/errors
// remain owned opaque handles. GPU library creation does not allocate host
// CPU executable memory. This does not enable pipelines or rendering.
int pc_jf_metal_enable_library_loading(PCJitFreeMetalBridge *);
// Independent one-shot opt-in before guest calls. Enables only real compute
// pipeline creation (29) from a checked function/device pair; functions still
// require library-loading opt-in. No dispatch, encoder or buffer is enabled.
// Both outputs are owned opaque handles and published in one checked 16-byte
// write at +16 of the 32-byte arguments. A readable descriptor may overlap
// the arguments/output: both inputs are snapshotted before native creation.
// Archive pointers/counts, serialization, and archive-miss flags are rejected.
// Buffer immutability bits 0...30 and a boolean threadgroup-width hint are
// forwarded to Metal; unsupported descriptor cases never reach the provider.
// The guest's unspecified padding byte is ignored and zeroed natively.
int pc_jf_metal_enable_compute_pipelines(PCJitFreeMetalBridge *);
// Independent one-shot opt-in before guest calls. Opcode 34 creates a genuine
// immutable render pipeline from a live same-device vertex function and an
// optional fragment function. All eight blend attachments and scalar fields
// are validated and forwarded; arbitrary guest padding is zeroed natively.
// Color formats are none/RGBA8/BGRA8 (including sRGB), depth formats are
// none/Depth32Float/Depth32Float_Stencil8, and stencil formats are
// none/Stencil8/Depth32Float_Stencil8. Sample counts 1/2/4/8 and tessellation
// factors 1...64 are forwarded for genuine Metal validation. Immutable buffer
// bits 0...30 are supported. Binary archives and enabled logic operations are
// rejected; a valid disabled logic operation is ignored and zeroed natively.
// Both input snapshots precede one 16-byte output publication at +16, including
// when the descriptor aliases the arguments/output. Native NSError is retained
// +1 and pipeline factory +1 is owned; nil/error results remain genuine.
// No encoder binding, vertex descriptor, linked-function factory or draw.
int pc_jf_metal_enable_render_pipelines(PCJitFreeMetalBridge *);
// Independent one-shot opt-in before guest calls. Opcode 20 creates an owned
// immutable depth/stencil state; no encoder binding or draw is enabled.
// Snapshot the 24-byte arguments and 16-byte descriptor before publishing
// one opaque handle at +16. Disabled faces' ignored payload is zeroed.
// Native provider transfers the original factory +1; nil remains nil.
int pc_jf_metal_enable_depth_stencil_states(PCJitFreeMetalBridge *);
// Opt-in before any call; original sampler factory +1 is tracked and its
// descriptor receives only the genuine native GPU identifier on success.
int pc_jf_metal_enable_sampler_states(PCJitFreeMetalBridge *);
// Checked CPU-producer Shared buffers with existing guest storage, and Private
// buffers without CPU storage. Shared data is copied to Metal-owned contents
// at creation and again before commit on the same device. The original guest
// address stays unchanged. With a bound SharedMemory provider, NULL Shared
// storage gets a new guest mapping of Metal-owned storage (both directions
// coherent; synchronization still required). Resource binding/draw/dispatch
// remain unsupported. No native contents pointer crosses to guest.
int pc_jf_metal_enable_producer_buffers(PCJitFreeMetalBridge *);
// Original event factories and current signaledValue, plus encodeSignalEvent
// on an uncommitted same-device command buffer. No fabricated completion,
// asynchronous guest callbacks, listener, or wait is implemented here.
int pc_jf_metal_enable_shared_events(PCJitFreeMetalBridge *);
// Internal scheduler leases, never native addresses exposed to guest code.
// Pin accepts only a live guest-owned shared event. Value works while that
// lease survives guest release; unpin clears the caller's lease on success.
uint32_t pc_jf_metal_pin_shared_event(PCJitFreeMetalBridge *,uint64_t handle);
uint32_t pc_jf_metal_shared_event_value(PCJitFreeMetalBridge *,uint64_t handle,uint64_t *value);
uint32_t pc_jf_metal_unpin_shared_event(PCJitFreeMetalBridge *,uint64_t *handle);
size_t pc_jf_metal_argument_bytes(uint32_t code);

typedef struct {
    uint64_t texture_handle;
    uint32_t width, height, rgba_bytes;
} PCJitFreeMetalClearSnapshot;
// Last completed native clear, keyed by its checked opaque texture identity;
// remains available after guest releases. NULL rgba with zero bytes queries
// metadata. Otherwise bytes must equal rgba_bytes. A failing NTSTATUS reports
// missing completion, failed native inspection or an invalid diagnostic input.
uint32_t pc_jf_metal_clear_snapshot(const PCJitFreeMetalBridge *, uint64_t texture_handle,
                                   void *rgba, size_t bytes, PCJitFreeMetalClearSnapshot *);

// Exact pack(8) sizes: retain/release/copy/commit 8, count/buffer/status 16,
// array_object/new_queue/new_texture/render_encoder 24, endEncoding 8.
// Device-property returns use 16 bytes, or 24 with a family/sample argument.
// Library/pipeline factories use 32 bytes, with error/object outputs at +16/+24.
// Default bridges reject device properties, queues and rendering operations.
// Returns a guest-copy error, or zero with a real NTSTATUS in nt_status.
// Invalid callbacks return -1. Unsupported operations fail; no raw pointer,
// arbitrary table index, encoder, callback or executable page crosses.
int32_t pc_jf_metal_call(PCJitFreeMetalBridge *, uint64_t module_token,
                        uint32_t code, uint64_t guest_arguments, size_t argument_bytes,
                        const PCJitFreeMetalGuestMemory *, uint32_t *nt_status);
void pc_jf_metal_stats(const PCJitFreeMetalBridge *, PCJitFreeMetalStats *);

// Releases all outstanding native references in deterministic bounded order,
// then frees the bridge. Cleanup failures and remaining references are reported
// in final_stats; failure is never reported as successful resource cleanup.
void pc_jf_metal_destroy(PCJitFreeMetalBridge *, PCJitFreeMetalStats *final_stats);

// iOS adapter for the existing statically linked signed DXMT Unix table.
// Implemented in JitFreeMetalProvider.m; host tests inject their own genuine
// upstream provider, so the generic bridge does not depend on Objective-C.
PCJitFreeMetalProvider pc_jf_metal_ios_provider(void);
#endif
