# Selected CEMS shader-generator sources

Imported at the creator's request to use useful game work from their CEMS
repository. Only the five files identified in provenance.json are included;
their bytes match the pinned upstream Git blobs. Existing headers/comments are
preserved. No independent licence grant is inferred from public visibility.
Third-party redistribution/licence qualification remains separate from this
private integration; no release or package publication is performed here.

Our offline adapter extracts only generation code into a build directory.
The original JIT source is retained for exact provenance, not built with its
system-compiler/dlopen implementation. The upstream parser/interpreter, Vulkan
driver, X11 dependencies, benchmark application and unrelated CEMS code are not
imported. Generated candidates remain outside HALLOW's default player registry.
