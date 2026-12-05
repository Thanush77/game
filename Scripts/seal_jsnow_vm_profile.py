#!/usr/bin/env python3
"""Verify completed candidate tests after a preparation/native header-binding report error."""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    folder=BASE/'vm-profile-qualified-v1';old=read(folder/'receipt.json');d=read(BASE/'vm-profile-candidate-v1/design.json')
    assert old['status']=='INCOMPLETE'and old['stage']=='ios-large-profile-rejected'and old['failure']=='AssertionError: '
    for n,h in old['artifactSHA256'].items():assert sha(folder/n)==h,n
    header='jsnow/Windows/PreparedAddressSpace.h';candidate=BASE/'vm-profile-candidate-v1/PreparedAddressSpace.candidate.h'
    assert sha(candidate)==sha(folder/'sources'/header)==d['candidateSHA256']==old['candidateSHA256']
    before=read(BASE/'vm-profile-before-v1/manifest.json')
    assert sha(ROOT/header)==old['sourceSHA256'][header]==before['filesSHA256'][header]
    manifest=read(folder/'prepared/manifest.json');assert manifest['sourceSHA256'][header]==old['sourceSHA256'][header]
    for n,h in old['sourceSHA256'].items():
        assert sha(ROOT/n)==h,n
        if(folder/'sources'/n).exists()and n!=header:assert sha(folder/'sources'/n)==h,n
    assert len(old['checks'])==10
    for level in ('O1','O3'):
        for profile in ('default','mac-2g'):
            for test in ('PreparedVirtualMemoryChecks','PreparedVMProfileChecks'):
                result=read(folder/(level+'-'+profile+'-'+test+'-run.stdout'))
                assert dict(test=test,optimization=level,profile=profile,**result)in old['checks']
                if test=='PreparedVirtualMemoryChecks':assert result['checks']>=40 and result['hostMappingsReleased']
                else:
                    assert result['vmLimit']==(0x40000000 if profile=='default'else 0x80000000)
                    assert result['originalSixAllocationSizesAndGuards']and result['quotaAndHostFailuresAtomic']and result['allHostMappingsReleased']
                assert not result['gameExecuted']
    for profile,exit_code in (('default',8),('mac-2g',0)):
        result=read(folder/('pe-'+profile+'-run.stdout'))
        assert result['status']==0 and result['exited']and result['exitCode']==exit_code and not result['interpreterInstructions']
        assert dict(test='originalSizeSequenceOwnedPE',profile=profile,**result)in old['checks']
    assert old['codeGuardRegression']==read(folder/'guards-run.stdout')and old['codeGuardRegression']['cases']==5
    assert old['defaultARM64CompileOnly']and old['largeProfileRejectedForIOS']
    assert(folder/'default-arm64.o').stat().st_size>0
    assert'not qualified for iPhone'in(folder/'ios-large-profile-rejected.stderr').read_text()
    # All completed commands compiled/read candidate headers through this exact
    # include path; the preparation manifest recorded ROOT's original header.
    commands=old['commands'];compiles=[c for c in commands if '-I'in c and '-fsyntax-only'not in c]
    assert len(compiles)==12
    for c in compiles:assert c[c.index('-I')+1]==str(folder/'sources/jsnow/Windows')
    sources={**old['sourceSHA256'],header:d['candidateSHA256'],'Scripts/seal_jsnow_vm_profile.py':sha(Path(__file__))}
    result={k:v for k,v in old.items()if k not in ('status','failure','stage','sourceSHA256','artifactSHA256')}
    result.update(status='EXPLICIT_MAC_2G_VM_PROFILE_REAL_ALLOCATIONS_AND_DEFAULT_FAILURES_QUALIFIED_NOT_GAMEPLAY',
        sourceSHA256=sources,failedReportingReceiptSHA256=sha(folder/'receipt.json'),
        candidateNativeHeaderSHA256=d['candidateSHA256'],preparationHeaderSHA256=manifest['sourceSHA256'][header],
        reportingOnlyRepair=True,nativeBinariesReusedNotRebuilt=True,rawEvidenceModified=False,
        reason='PreparePE source closure overwrote native candidate-header binding after preparation; exact native include/source checked separately')
    with a.output.open('x')as f:f.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(status=result['status'],checks=len(result['checks']),codeGuardCases=5)))
if __name__=='__main__':main()
