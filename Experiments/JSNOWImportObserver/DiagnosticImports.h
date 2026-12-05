#ifndef JSNOW_DIAGNOSTIC_IMPORTS_H
#define JSNOW_DIAGNOSTIC_IMPORTS_H
#include "PreparedPE.h"
#include <stdio.h>

/* Investigation only. An unresolved import binds to an explicit terminal
 * observation gate, never a successful Windows API stub. Not a production
 * loader, module-presence claim or permission to enable a title's Play path. */
#define JN_DIAGNOSTIC_IMPORT_LIMIT 512U
#define JN_DIAGNOSTIC_TRACE_LIMIT 512U
#define JN_DIAGNOSTIC_IMPORT_BASE UINT64_C(0x7ffc10000000)
typedef struct {
    char library[128],name[256];
    uint64_t target;
    unsigned supported;
} JNDiagnosticImport;
typedef struct {
    unsigned binding,handled;
    uint64_t ip,target,registers_before[16],rax_after;
    uint32_t flags_before,flags_after;
    unsigned argument_name_captured;
    char argument_name[128];
} JNDiagnosticImportCall;
typedef struct {
    JNPreparedBackend inner;
    JNPreparedImportResolver resolver;
    void *resolver_owner;
    JNDiagnosticImport bindings[JN_DIAGNOSTIC_IMPORT_LIMIT];
    JNDiagnosticImportCall calls[JN_DIAGNOSTIC_TRACE_LIMIT];
    unsigned binding_count,call_count,unsupported_calls,unbound_native_calls,trace_overflow;
} JNDiagnosticImports;
int jn_diagnostic_imports_initialize(JNDiagnosticImports *,const JNPreparedBackend *,JNPreparedImportResolver,void *);
int jn_diagnostic_imports_resolve(void *,const char *,const char *,uint64_t *);
JNPreparedBackend jn_diagnostic_imports_backend(JNDiagnosticImports *);
void jn_diagnostic_imports_json(const JNDiagnosticImports *,FILE *);
#endif
