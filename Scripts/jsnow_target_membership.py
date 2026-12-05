"""Exact, reversible derivation of the sole target-membership optimization."""
REPLACEMENTS=(
('#include "PreparedPE.h"\n','#include "PreparedPE.h"\n#include "PreparedTargetMembership.h"\n'),
('    uint32_t tls_offset;\n','    uint32_t tls_offset;\n    unsigned returns_sorted;\n'),
('    unsigned cpu_profile_set,cpu_profile_locked;\n','    unsigned cpu_profile_set,cpu_profile_locked;\n    unsigned root_code_sorted,root_returns_sorted;\n'),
('''    for(size_t index=0;index<jn_prepared_code_target_count;index++)
        if(jn_prepared_code_targets[index]==target)return 1;''','''    if(jn_prepared_targets_contain(jn_prepared_code_targets,jn_prepared_code_target_count,target,
            cpu->context->process->root_code_sorted))return 1;'''),
('    if(m)for(size_t i=0;i<m->program->code_count;i++)if(m->program->code_targets[i]==target)return 1;',
 '''    /* Library code targets are strictly ordered by image_map's admission. */
    if(m && jn_prepared_targets_contain(m->program->code_targets,m->program->code_count,target,1))return 1;'''),
('    for(size_t i=0;i<jn_prepared_return_site_count;i++)if(jn_prepared_return_sites[i]==target)return 1;',
 '''    if(jn_prepared_targets_contain(jn_prepared_return_sites,jn_prepared_return_site_count,target,
            cpu->context->process->root_returns_sorted))return 1;'''),
('    if(m)for(size_t i=0;i<m->program->return_count;i++)if(m->program->return_sites[i]==target)return 1;',
 '    if(m && jn_prepared_targets_contain(m->program->return_sites,m->program->return_count,target,m->returns_sorted))return 1;'),
('    mapped.program=p;mapped.image=malloc(library_bytes(p));',
 '''    mapped.program=p;mapped.returns_sorted=(unsigned)jn_prepared_targets_sorted(p->return_sites,p->return_count);
    mapped.image=malloc(library_bytes(p));'''),
('    atomic_init(&session->context.process->executing,false);',
 '''    atomic_init(&session->context.process->executing,false);
    session->context.process->root_code_sorted=(unsigned)jn_prepared_targets_sorted(jn_prepared_code_targets,jn_prepared_code_target_count);
    session->context.process->root_returns_sorted=(unsigned)jn_prepared_targets_sorted(jn_prepared_return_sites,jn_prepared_return_site_count);'''),
)
def derive(source):
    result=source
    for old,new in REPLACEMENTS:
        assert result.count(old)==1
        result=result.replace(old,new)
    restored=result
    for old,new in reversed(REPLACEMENTS):
        assert restored.count(new)==1
        restored=restored.replace(new,old)
    assert restored==source
    return result
