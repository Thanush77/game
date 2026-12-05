#!/usr/bin/env python3
"""Test report acceptance without a device; synthetic metadata is never evidence."""
import argparse
import copy
import json
from pathlib import Path

from run_jit_free_clock_device import qualify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True,
                        help='Completed production host checker report.')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    host = json.loads(args.report.read_text())
    requirements = dict(require_tls=True, require_modules=True, require_memory=True,
                        require_wine_core=True,require_wine_process='wineProcess' in host,require_wine_files='wineFiles' in host,
                        require_wine_loader='wineLoader' in host)
    cases = []

    def expect(name, report, accepted=False, **kwargs):
        actual = qualify(report, **requirements, **kwargs)
        cases.append(dict(name=name, passed=actual == accepted))
        if actual != accepted:
            raise AssertionError('Unexpected qualification result: ' + name)

    expect('A real Mac result is not an iPhone result', host)
    synthetic = copy.deepcopy(host)
    synthetic.update(scope='PHYSICAL IPHONE TEST', hardwareModel='iPhone18,2',
                     runID='SYNTHETIC-QUALIFICATION-FIXTURE-NOT-A-DEVICE-RUN')
    expect('Complete synthetic acceptance fixture', synthetic, True)
    expect('Reject a previously collected run', synthetic,
           previous_run=synthetic['runID'])
    expect('Reject a report predating the armed test', synthetic,
           armed_at='9999-01-01T00:00:00+00:00')

    def reject(name, path, value):
        report = copy.deepcopy(synthetic)
        target = report
        for item in path[:-1]:
            target = target[item]
        target[path[-1]] = value
        expect(name, report)

    reject('Debugger attached', ['debuggerState'], 1)
    reject('Missing real Wine section', ['wineCore'], None)
    reject('Incomplete real Wine cases', ['wineCore', 'cases'],
           synthetic['wineCore']['cases'][:-1])
    reject('Changed NTDLL binary', ['wineCore', 'fixtureSHA256', 'ntdll.dll'], '0' * 64)
    reject('Host executable allocation requested',
           ['wineCore', 'hostExecutableAllocationRequested'], True)
    reject('Fault in relocated NTDLL workload',
           ['wineCore', 'cases', 2, 'faultInstructionPointer'], 0x200000100)
    reject('Incorrect relocation count',
           ['wineCore', 'cases', 2, 'wineRelocatedFields'], 0)
    reject('Guest allocation leaked',
           ['wineCore', 'cases', 3, 'outstandingGuestReservedBytes'], 8192)
    reject('Unimplemented syscall reported as implemented',
           ['wineCore', 'cases', 3, 'ntUnimplementedCalls'], 0)
    reject('Missing NT calls', ['wineCore', 'cases', 3, 'ntSyscallCalls'], 6)
    reject('DLL attach never ran', ['wineCore', 'cases', 0, 'dllAttachCalls'], 0)
    reject('Guest result not validated', ['wineCore', 'cases', 0, 'outputsValidated'], False)
    reject('Incomplete TLS workload', ['staticTLS', 'cases'], [])
    reject('Incorrect PRIVATE memory result',
           ['guestMemory', 'cases', 0, 'guestFunctionValues'], [42, 42])
    reject('False claim of complete Wine integration', ['fullWineIntegrated'], True)
    reject('False claim of a GTA test', ['gtaVTested'], True)
    if requirements['require_wine_process']:
        reject('Missing Windows process section', ['wineProcess'], None)
        reject('Real DLL startup never completed', ['wineProcess','cases',0,'dllAttachCalls'], 1)
        reject('Original client checks never passed', ['wineProcess','cases',0,'processChecks'], 0)
        reject('Process imports used component gates', ['wineProcess','cases',0,'allImportsUseRealWineDLLs'], False)
        reject('Process heap bootstrap failed', ['wineProcess','cases',0,'bootstrapValue'], 1)
        reject('Unsupported NT services hidden', ['wineProcess','unsupportedNTServicesRemain'], False)
        reject('Locale data identity missing', ['wineProcess','nlsSHA256'], {})
    if requirements['require_wine_files']:
        reject('Missing Windows file section',['wineFiles'],None)
        reject('No original file checks',['wineFiles','cases',0,'fileChecks'],0)
        reject('File handle leaked',['wineFiles','cases',0,'outstandingFileHandles'],1)
        reject('Wrong read bytes',['wineFiles','cases',0,'fileBytesRead'],0)
        reject('Changed file workload',['wineFiles','fixtureSHA256','file-main.exe'],'0'*64)
        reject('File imports replaced',['wineFiles','cases',0,'allImportsUseRealWineDLLs'],False)
        reject('Asynchronous IO falsely claimed',['wineFiles','asynchronousIOIntegrated'],True)
        reject('Mapped file checks absent',['wineFiles','cases',0,'sectionChecks'],0)
        reject('Section handle leaked',['wineFiles','cases',0,'outstandingSectionHandles'],1)
        reject('Mapped view leaked',['wineFiles','cases',0,'outstandingSectionViews'],1)
        reject('Mapped bytes incorrect',['wineFiles','cases',0,'sectionBytesLoaded'],0)
        reject('Map syscall never ran',['wineFiles','cases',0,'sectionMaps'],0)
        reject('Missing image mapping support',['wineFiles','imageSectionsIntegrated'],False)
        reject('Dynamic Wine loader falsely claimed',['wineFiles','dynamicWineLoaderIntegrated'],True)
        reject('Loader relocation falsely claimed',['wineFiles','loaderImportsAndRelocationsIntegrated'],True)
        reject('Original image checks absent',['wineFiles','cases',0,'imageChecks'],0)
        reject('Image mapped size incorrect',['wineFiles','cases',0,'imageMappedSize'],0)
        reject('Image sections never created',['wineFiles','cases',0,'imageSectionsCreated'],0)
        reject('Second image never mapped',['wineFiles','cases',0,'imageViewsMapped'],1)
        reject('Image metadata never queried',['wineFiles','cases',0,'imageInformationQueries'],0)
        reject('Changed image fixture',['wineFiles','fixtureSHA256','assets/image.dll'],'0'*64)
        reject('Shared writes falsely claimed',['wineFiles','sharedWritableViewsIntegrated'],True)

    if requirements['require_wine_loader']:
        reject('Missing dynamic loader section',['wineLoader'],None)
        reject('Loader workload never executed',['wineLoader','originalWineDynamicLoaderExecuted'],False)
        reject('Loader checks failed',['wineLoader','cases',0,'loaderChecks'],0)
        reject('DLL was not relocated',['wineLoader','cases',0,'dynamicImageBase'],0x190000000)
        reject('DLL address unaligned',['wineLoader','cases',0,'dynamicImageBase'],0x400000001)
        reject('Loader view leaked',['wineLoader','cases',0,'outstandingSectionViews'],1)
        reject('Loader fixture changed',['wineLoader','moduleSHA256','loader-main.exe'],'0'*64)
        reject('Full Windows falsely claimed',['wineLoader','fullWindowsProcessesIntegrated'],True)
        reject('GTA startup falsely claimed',['wineLoader','gtaVTested'],True)
    result = dict(passed=True, testCases=len(cases), cases=cases,
                  scope='Synthetic report acceptance/rejection only',
                  physicalIPhoneTested=False, gtaVTested=False)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(f'{len(cases)} report qualification cases passed; no device test performed.')


if __name__ == '__main__':
    main()
