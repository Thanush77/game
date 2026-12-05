#ifndef JSNOW_PREPARED_SHADERS_H
#define JSNOW_PREPARED_SHADERS_H
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif
enum { JN_SHADER_OK=0, JN_SHADER_INPUT=1, JN_SHADER_COMPILE=2,
       JN_SHADER_CACHE=3, JN_SHADER_METAL=4, JN_SHADER_MEMORY=5 };
typedef struct {
    const uint8_t *bytecode,*vertex_bytecode;
    size_t bytecode_bytes,vertex_bytes;
    uint32_t stage,sample_mask,unorm_output_mask;
} JNShaderRequest;
typedef struct {
    uint8_t *library;
    size_t library_bytes;
    uint32_t cache_hit,constant_table,argument_table,constant_count,argument_count;
    char cache_key[65],function_name[96];
} JNPreparedShader;
int jn_shader_prepare(const JNShaderRequest *,const char *cache_directory,JNPreparedShader *);
int jn_shader_bytecode_stage(const uint8_t *,size_t);
void jn_shader_release(JNPreparedShader *);
int jn_prepared_shader_device_checks(const char *fixture_directory,const char *cache_directory,const char *report_path);
#ifdef __cplusplus
}
#endif
#endif
