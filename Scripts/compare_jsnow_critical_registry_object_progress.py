"""Bind the qualified per-object host build while retaining the registry proof."""
import compare_jsnow_critical_registry_progress as parent
ROOT,BASE,CAPTURE,FOLDER,DESIGN,WIN32,read,sha = (parent.ROOT,parent.BASE,parent.CAPTURE,parent.FOLDER,
    parent.DESIGN,parent.WIN32,parent.read,parent.sha)


def load_inputs():
    inputs=parent.load_inputs()
    qp=BASE/'critical-registry-object-qualified-v1/receipt.json';q=read(qp);parent.core.verify_files(qp.parent,q)
    assert q['status']=='SEPARATE_O3_NON_LTO_BACKEND_PUBLIC_SDK_LIFECYCLE_QUALIFIED_NOT_GAMEPLAY'
    assert q['candidateRuntimeSHA256']==inputs['design']['candidateRuntimeSHA256']
    assert q['registryQualificationSHA256']==inputs['qualificationSHA256'] and q['backendLTO'] is False
    inputs.update(objectQualification=q,objectQualificationSHA256=sha(qp));return inputs


def compare(inputs,after,manifest,source):
    assert after['backendObjectQualificationSHA256']==inputs['objectQualificationSHA256']
    assert after['backendCompiledSeparatelyWithoutLTO'] and after['hostBackendLinkModeChanged']
    path=after['backendObjectPath'];assert sha(path)==after['backendObjectSHA256']
    compile_command=next(c for c in after['commands']if path in c and '-c'in c)
    assert '-O3'in compile_command and not any('flto'in f for f in compile_command)
    assert '-DJN_PREPARED_MAC_STARTUP_VM_2G=1'in compile_command
    assert str(__import__('pathlib').Path(path).parent/'sources'/WIN32) in compile_command
    link=next(c for c in after['commands']if '-o'in c and c[c.index('-o')+1].endswith('/owned-startup'))
    assert path in link and not any(c.endswith('/sources/'+WIN32)for c in link)
    proof=parent.compare(inputs,after,manifest,source)
    return dict(**proof,backendSeparateObjectQualificationSHA256=inputs['objectQualificationSHA256'],
        onlyHostBackendLTOModeChanged=True,backendSourceOrOptimizationLevelChanged=False,nativeLimitsChanged=False)
