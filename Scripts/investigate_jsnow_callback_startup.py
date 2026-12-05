#!/usr/bin/env python3
"""Replay the original GTA startup after independently qualified loader changes.

This is a bounded Mac investigation, not title qualification. The historical
optimized driver retains its original admission rules. This separate experiment
requires current callback/guard/prefix qualifications, fresh preparation with
identical original bytes and instruction operations, and the sealed native
function oracle. It never restores a guest checkpoint or increases old limits.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
B5 = ROOT / 'Reports/local/jsnow-m6-20261105'
B7 = ROOT / 'Reports/local/jsnow-m6-20261107'


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(path.read_text())


def check_artifacts(directory, record, key='artifactsSHA256'):
    for name, digest in record.get(key, {}).items():
        if sha(directory / name) != digest:
            raise ValueError('Sealed artifact differs: ' + str(directory / name))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--processor-checks', type=Path,
                        help='Admit only the independently qualified three-edit processor-number backend change')
    parser.add_argument('--topology-checks', type=Path,
                        help='Admit only the qualified added topology body/export after the processor-number change')
    parser.add_argument('--reuse-translation-build', type=Path,
                        help='Reuse sealed native translation objects with identical source, compiler and commands; never guest state')
    parser.add_argument('--filesystem-checks', type=Path,
                        help='Admit the independently qualified filesystem/link addition, retaining all previous source checks')
    parser.add_argument('--dll-search-checks', type=Path,
                        help='Admit only qualified process DLL-search policy and catalog-candidate consumer additions')
    parser.add_argument('--locale-checks', type=Path,
                        help='Admit the qualified bounded BOOL iterator and actual supported-locale adapter only')
    parser.add_argument('--comparison-checks', type=Path,
                        help='Admit only independently qualified weighted comparison, nine-argument reads and explicit locale configuration')
    parser.add_argument('--date-checks', type=Path,
                        help='Admit only qualified Gregorian formatting, actual locale identity and explicit date environment')
    parser.add_argument('--locale-info-checks', type=Path,
                        help='Admit only qualified typed locale information and guarded four-argument adapter')
    parser.add_argument('--time-checks', type=Path,
                        help='Admit only qualified time formatting, six-argument adaptation and independent clock policy')
    parser.add_argument('--user-locale-name-checks', type=Path,
                        help='Admit only qualified canonical user locale-name profiles and two-argument SDK output')
    parser.add_argument('--valid-locale-name-checks', type=Path,
                        help='Admit only qualified immutable supported-name membership and checked SDK reads')
    args = parser.parse_args()
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    if any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()):
        raise ValueError('Sole build/execution lane is busy')
    processor = topology = filesystem = dll_search = locales = comparison = dates = locale_info = times = user_locale_names = valid_locale_names = None
    backend_name = 'jsnow/Windows/PreparedWin32.c'
    header_name = 'jsnow/Windows/PreparedWin32.h'
    backend_text = (ROOT / backend_name).read_text()
    header_text = (ROOT / header_name).read_text()
    core_name, core_header = 'jsnow/Windows/PreparedPE.c', 'jsnow/Windows/PreparedPE.h'
    comparison_name = 'jsnow/Windows/PreparedCompareString.inc'
    comparison_text = (ROOT / comparison_name).read_text()
    if args.valid_locale_name_checks:
        if not args.user_locale_name_checks:
            raise ValueError('Name validation admission requires actual user-name predecessor')
        valid_locale_names=read(args.valid_locale_name_checks)
        if valid_locale_names.get('failure') or valid_locale_names['status']!='PINNED_SUPPORTED_LOCALE_VALIDATION_SDK_AND_REJECTIONS_VERIFIED_NOT_GAMEPLAY':
            raise ValueError('Supported-name validation SDK/rejections/regressions must qualify')
        for name,digest in valid_locale_names['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Qualified validation source changed: '+name)
        check_artifacts(args.valid_locale_name_checks.parent,valid_locale_names)
        if sha(args.user_locale_name_checks)!=valid_locale_names['previousQualificationSHA256']:
            raise ValueError('Validation belongs to another qualified predecessor')
        valid_name_boundary=B7/'gta-user-locale-name-startup-v1/receipt.json'
        valid_name_before=ROOT/'Reports/local/jsnow-m6-20261108/valid-locale-before-v2'
        valid_name_archive=read(valid_name_before/'manifest.json')['filesSHA256']
        if sha(valid_name_before/backend_name)!=valid_name_archive[backend_name] or read(valid_name_boundary)['sourceSHA256'][backend_name]!=valid_name_archive[backend_name]:
            raise ValueError('Validation predecessor differs from the actual runtime')
        backend_text=backend_text.replace('    KERNEL_EXPORT(61,GetUserDefaultLocaleName),\n    KERNEL_EXPORT(62,IsValidLocaleName)\n','    KERNEL_EXPORT(61,GetUserDefaultLocaleName)\n')
        backend_text=backend_text.replace('#include "PreparedValidLocaleName.inc"\n','')
        backend_text=backend_text.replace('    if(!strcmp(name,"IsValidLocaleName"))return jnvl_valid(cpu,first);\n','')
        if backend_text!=(valid_name_before/backend_name).read_text():
            raise ValueError('Runtime differs beyond qualified validation additions')

    def before_valid_name_digest(name):
        if valid_locale_names and name==backend_name:return valid_name_archive[name]
        return sha(ROOT/name)

    if args.user_locale_name_checks:
        if not args.time_checks:
            raise ValueError('User-name admission requires actual time predecessor')
        user_locale_names = read(args.user_locale_name_checks)
        if user_locale_names.get('failure') or user_locale_names['status'] != 'REAL_SDK_USER_DEFAULT_CANONICAL_LOCALE_NAME_VERIFIED_NOT_WINDOWS_OR_GTA_QUALIFICATION':
            raise ValueError('Canonical default names and SDK/rejections/regressions must qualify')
        for name, digest in user_locale_names['sourceSHA256'].items():
            if before_valid_name_digest(name) != digest:
                raise ValueError('Qualified user-name source changed: ' + name)
        check_artifacts(args.user_locale_name_checks.parent, user_locale_names)
        user_name_boundary = B7 / 'gta-time-startup-v1/receipt.json'
        if sha(user_name_boundary) != user_locale_names['originalBoundaryReceiptSHA256'] or sha(args.time_checks) != user_locale_names['timeReceiptSHA256']:
            raise ValueError('User-name qualification belongs to another actual boundary')
        user_name_before = B7 / 'user-locale-name-before-v1'
        user_name_archive = read(user_name_before / 'manifest.json')['filesSHA256']
        for name in (backend_name, comparison_name):
            if sha(user_name_before / name) != user_name_archive[name] or read(user_name_boundary)['sourceSHA256'][name] != user_name_archive[name]:
                raise ValueError('User-name predecessor differs from actual runtime: ' + name)
        backend_text = backend_text.replace('    KERNEL_EXPORT(60,GetTimeFormatEx),\n    KERNEL_EXPORT(61,GetUserDefaultLocaleName)\n', '    KERNEL_EXPORT(60,GetTimeFormatEx)\n')
        backend_text = backend_text.replace('    int user_locale_name_canonical;\n', '')
        backend_text = backend_text.replace('#include "PreparedUserLocaleName.inc"\n', '')
        backend_text = backend_text.replace('    if(!strcmp(name,"GetUserDefaultLocaleName"))return jnln_get(state,cpu,first,second);\n', '')
        comparison_text = comparison_text.replace('    state->user_locale_name_canonical=jnln_canonical_profile(user,du);\n', '')
        if backend_text != (user_name_before / backend_name).read_text() or comparison_text != (user_name_before / comparison_name).read_text():
            raise ValueError('Runtime differs beyond qualified user-name additions')

    def before_user_name_digest(name):
        if user_locale_names and name in (backend_name, comparison_name):
            return user_name_archive[name]
        return before_valid_name_digest(name)

    if args.time_checks:
        if not args.locale_info_checks:
            raise ValueError('Time admission requires the actual locale-info predecessor')
        times = read(args.time_checks)
        if times.get('failure') or times['status'] != 'REAL_SDK_SIX_ARGUMENT_TIME_FORMAT_AND_EXPLICIT_ENVIRONMENT_VERIFIED_NOT_WINDOWS_OR_GTA_QUALIFICATION':
            raise ValueError('Actual time formatter/environment/SDK and regressions must qualify')
        for name, digest in times['sourceSHA256'].items():
            if before_user_name_digest(name) != digest:
                raise ValueError('Qualified time source changed: ' + name)
        check_artifacts(args.time_checks.parent, times)
        time_boundary = B7 / 'gta-locale-info-startup-v1/receipt.json'
        if sha(time_boundary) != times['originalBoundaryReceiptSHA256'] or sha(args.locale_info_checks) != times['localeInfoReceiptSHA256']:
            raise ValueError('Time qualification belongs to another locale-info boundary')
        time_before = B7 / 'time-before-v1'
        time_archive = read(time_before / 'manifest.json')['filesSHA256']
        for name in (backend_name, header_name):
            if sha(time_before / name) != time_archive[name] or read(time_boundary)['sourceSHA256'][name] != time_archive[name]:
                raise ValueError('Time predecessor differs from actual original runtime: ' + name)
        backend_text = backend_text.replace('#define JN_TIME_API static\n#include "PreparedTime.inc"\n#undef JN_TIME_API\n', '')
        backend_text = backend_text.replace('    KERNEL_EXPORT(59,GetLocaleInfoEx),\n    KERNEL_EXPORT(60,GetTimeFormatEx)\n', '    KERNEL_EXPORT(59,GetLocaleInfoEx)\n')
        backend_text = backend_text.replace('    struct { int configured;JNPreparedLocalTimeSource clock;void *context; } time_environment;\n', '')
        backend_text = backend_text.replace('#include "PreparedTimeFormat.inc"\n', '')
        backend_text = backend_text.replace('    if(!strcmp(name,"GetTimeFormatEx"))return jnt_format(state,cpu,first,(uint32_t)second,third,cpu->reg[9]);\n', '')
        begin = header_text.index('/* Independent virtual time profile: pinned immutable patterns/markers, no time')
        end = header_text.index('/* Trusted filesystem-search stage, NOT LoadLibrary/GetModuleHandle.', begin)
        header_text = header_text[:begin] + header_text[end:]
        if backend_text != (time_before / backend_name).read_text() or header_text != (time_before / header_name).read_text():
            raise ValueError('Runtime differs beyond qualified time additions')

    def before_time_digest(name):
        if times and name in (backend_name, header_name):
            return time_archive[name]
        return before_user_name_digest(name)

    if args.locale_info_checks:
        if not args.date_checks:
            raise ValueError('Locale-info admission requires the actual date predecessor')
        locale_info = read(args.locale_info_checks)
        if locale_info.get('failure') or locale_info['status'] != 'REAL_SDK_TYPED_LOCALE_INFORMATION_AND_BASELINE_PREFERENCES_VERIFIED_NOT_WINDOWS_OR_GTA_QUALIFICATION':
            raise ValueError('Actual SDK typed locale information and regressions must qualify')
        for name, digest in locale_info['sourceSHA256'].items():
            if before_time_digest(name) != digest:
                raise ValueError('Qualified locale-info source changed: ' + name)
        check_artifacts(args.locale_info_checks.parent, locale_info)
        info_boundary = B7 / 'gta-date-startup-v1/receipt.json'
        if sha(info_boundary) != locale_info['originalBoundaryReceiptSHA256'] or sha(args.date_checks) != locale_info['dateReceiptSHA256']:
            raise ValueError('Locale-info qualification belongs to another date boundary')
        info_before = B7 / 'locale-info-before-v1'
        info_archive = read(info_before / 'manifest.json')['filesSHA256']
        if sha(info_before / backend_name) != info_archive[backend_name] or read(info_boundary)['sourceSHA256'][backend_name] != info_archive[backend_name]:
            raise ValueError('Locale-info predecessor differs from actual original runtime')
        backend_text = backend_text.replace('#define JN_LOCALE_INFO_API static\n#include "PreparedLocaleInfo.inc"\n#undef JN_LOCALE_INFO_API\n', '')
        backend_text = backend_text.replace('    KERNEL_EXPORT(58,GetDateFormatEx),\n    KERNEL_EXPORT(59,GetLocaleInfoEx)\n', '    KERNEL_EXPORT(58,GetDateFormatEx)\n')
        backend_text = backend_text.replace('#include "PreparedLocaleInfoAdapter.inc"\n', '')
        backend_text = backend_text.replace('    if(!strcmp(name,"GetLocaleInfoEx"))return jnli_guest(state,cpu,first,(uint32_t)second,third,cpu->reg[9]);\n', '')
        if backend_text != (info_before / backend_name).read_text():
            raise ValueError('Runtime differs beyond qualified locale-info additions')

    def before_info_digest(name):
        if locale_info and name == backend_name:
            return info_archive[name]
        return before_time_digest(name)

    if args.date_checks:
        if not args.comparison_checks:
            raise ValueError('Date admission requires the actual comparison predecessor')
        dates = read(args.date_checks)
        if dates.get('failure') or dates['status'] != 'REAL_SDK_SEVEN_ARGUMENT_DATE_FORMAT_AND_EXPLICIT_ENVIRONMENT_VERIFIED_NOT_WINDOWS_OR_GTA_QUALIFICATION':
            raise ValueError('Actual SDK date formatting/environment and regressions must qualify')
        for name, digest in dates['sourceSHA256'].items():
            if before_info_digest(name) != digest:
                raise ValueError('Qualified date source changed: ' + name)
        check_artifacts(args.date_checks.parent, dates)
        date_boundary = B7 / 'gta-comparison-startup-v1/receipt.json'
        if sha(date_boundary) != dates['originalBoundaryReceiptSHA256'] or sha(args.comparison_checks) != dates['comparisonReceiptSHA256']:
            raise ValueError('Date qualification does not belong to actual comparison boundary')
        date_before = B7 / 'date-before-v1'
        date_archive = read(date_before / 'manifest.json')['filesSHA256']
        actual_date_sources = read(date_boundary)['sourceSHA256']
        for name in (backend_name, header_name, comparison_name):
            if sha(date_before / name) != date_archive[name] or actual_date_sources[name] != date_archive[name]:
                raise ValueError('Date predecessor is not actual original runtime: ' + name)
        backend_text = backend_text.replace('#define JN_DATE_API static\n#include "PreparedDate.inc"\n#undef JN_DATE_API\n', '')
        backend_text = backend_text.replace('    KERNEL_EXPORT(57,CompareStringEx),\n    KERNEL_EXPORT(58,GetDateFormatEx)\n', '    KERNEL_EXPORT(57,CompareStringEx)\n')
        backend_text = backend_text.replace('    struct { unsigned user,system;int configured;unsigned user_locale,system_locale; } nls;\n    struct { int configured;JNPreparedLocalDateSource clock;void *context; } date;\n', '    struct { unsigned user,system;int configured; } nls;\n')
        backend_text = backend_text.replace('#include "PreparedDateFormat.inc"\n', '')
        backend_text = backend_text.replace('    if(!strcmp(name,"GetDateFormatEx"))return jnd_format(state,cpu,first,(uint32_t)second,third,cpu->reg[9]);\n', '')
        begin = header_text.index('/* Trusted owner chooses the virtual date environment before any guest API.')
        end = header_text.index('/* Trusted filesystem-search stage, NOT LoadLibrary/GetModuleHandle.', begin)
        header_text = header_text[:begin] + header_text[end:]
        comparison_text = comparison_text.replace('    unsigned u,s,du,ds;\n', '    unsigned u,s;\n')
        comparison_text = comparison_text.replace('    if(!state || state->process_id || !jn_collation_locale(user,&u) || !jn_collation_locale(system,&s) ||\n       !jn_date_locale(user,&du) || !jn_date_locale(system,&ds))return 0;\n', '    if(!state || state->process_id || !jn_collation_locale(user,&u) || !jn_collation_locale(system,&s))return 0;\n')
        comparison_text = comparison_text.replace('    state->nls.user=u;state->nls.system=s;state->nls.user_locale=du;state->nls.system_locale=ds;\n    state->nls.configured=1;return 1;\n', '    state->nls.user=u;state->nls.system=s;state->nls.configured=1;return 1;\n')
        for name, value in ((backend_name,backend_text),(header_name,header_text),(comparison_name,comparison_text)):
            if value != (date_before / name).read_text():
                raise ValueError('Runtime differs beyond qualified date/default-identity additions: ' + name)

    def before_date_digest(name):
        if dates and name in (backend_name, header_name, comparison_name):
            return date_archive[name]
        return before_info_digest(name)

    if args.comparison_checks:
        if not args.locale_checks:
            raise ValueError('Comparison admission requires the actual locale predecessor')
        comparison = read(args.comparison_checks)
        if comparison.get('failure') or comparison['status'] != 'REAL_SDK_NINE_ARGUMENT_WEIGHTED_COMPARISON_AND_REJECTIONS_VERIFIED_NOT_WINDOWS_OR_GTA_QUALIFICATION':
            raise ValueError('Real weighted comparison, SDK arguments and rejection qualification required')
        for name, digest in comparison['sourceSHA256'].items():
            if before_date_digest(name) != digest:
                raise ValueError('Qualified comparison source changed: ' + name)
        check_artifacts(args.comparison_checks.parent, comparison)
        comparison_boundary = B7 / 'gta-locale-startup-v1/receipt.json'
        if sha(comparison_boundary) != comparison['originalBoundaryReceiptSHA256']:
            raise ValueError('Comparison qualification belongs to another original boundary')
        comparison_before = B7 / 'comparison-before-v1'
        comparison_archive = read(comparison_before / 'manifest.json')['filesSHA256']
        actual_comparison_sources = read(comparison_boundary)['sourceSHA256']
        for name in (backend_name, header_name):
            if sha(comparison_before / name) != comparison_archive[name] or actual_comparison_sources[name] != comparison_archive[name]:
                raise ValueError('Comparison predecessor is not the actual original runtime')
        backend_text = backend_text.replace('#define JN_COLLATION_API static\n#include "PreparedCollation.inc"\n#undef JN_COLLATION_API\n', '')
        backend_text = backend_text.replace('    KERNEL_EXPORT(56,EnumSystemLocalesEx),\n    KERNEL_EXPORT(57,CompareStringEx)\n', '    KERNEL_EXPORT(56,EnumSystemLocalesEx)\n')
        backend_text = backend_text.replace('    struct { unsigned user,system;int configured; } nls;\n', '')
        backend_text = backend_text.replace('    if(!cpu || !value || index<4 || index>8)return 0;\n', '    if(index<4 || index>5)return 0;\n')
        backend_text = backend_text.replace('    if(cpu->reg[4]>UINT64_MAX-offset || cpu->reg[4]+offset>UINT64_MAX-7)return 0;\n', '    if(cpu->reg[4]>UINT64_MAX-offset)return 0;\n')
        backend_text = backend_text.replace('#include "PreparedCompareString.inc"\n', '')
        backend_text = backend_text.replace('    if(!strcmp(name,"CompareStringEx"))return jnc_compare(state,cpu,first,(uint32_t)second,third,(int32_t)(uint32_t)cpu->reg[9]);\n', '')
        begin = header_text.index('/* Snapshot actual owner-selected virtual Windows user/system locale defaults')
        end = header_text.index('/* Trusted filesystem-search stage, NOT LoadLibrary/GetModuleHandle.', begin)
        header_text = header_text[:begin] + header_text[end:]
        if backend_text != (comparison_before / backend_name).read_text() or header_text != (comparison_before / header_name).read_text():
            raise ValueError('Runtime differs beyond qualified comparison additions and argument reader')

    def before_comparison_digest(name):
        if comparison and name in (backend_name, header_name):
            return comparison_archive[name]
        return before_date_digest(name)

    if args.locale_checks:
        if not args.dll_search_checks:
            raise ValueError('Locale admission requires the actual DLL-search predecessor')
        locales = read(args.locale_checks)
        if locales.get('failure') or locales['status'] != 'REAL_1001_LOCALE_BOOL_CALLBACK_ITERATION_AND_LIFETIME_VERIFIED_NOT_GTA_OR_WINDOWS_INSTALLATION_EQUIVALENCE':
            raise ValueError('Actual locale callback/ownership and legacy regression qualification required')
        for name, digest in locales['sourceSHA256'].items():
            if before_comparison_digest(name) != digest:
                raise ValueError('Qualified locale source changed: ' + name)
        check_artifacts(args.locale_checks.parent, locales)
        locale_boundary = B7 / 'gta-dll-search-startup-v1/receipt.json'
        if sha(locale_boundary) != locales['originalBoundaryReceiptSHA256']:
            raise ValueError('Locale qualification belongs to another original boundary')
        locale_before = B7 / 'locale-before-v1'
        locale_archive = read(locale_before / 'manifest.json')['filesSHA256']
        previous_sources = read(locale_boundary)['sourceSHA256']
        for name in (core_name, core_header, backend_name, header_name):
            if sha(locale_before / name) != locale_archive[name] or previous_sources[name] != locale_archive[name]:
                raise ValueError('Locale predecessor is not the actual original runtime')
        core_text = (ROOT / core_name).read_text().replace('#include "PreparedBoolEnumeration.inc"\n', '')
        fields = ('    JNPreparedBoolEnumerator enumerator;\n'
                  '    size_t enumeration_limit,enumeration_calls;\n'
                  '    int enumeration_owned;\n')
        if core_text.count(fields) != 1:
            raise ValueError('Locale callback frame extension differs')
        core_text = core_text.replace(fields, '')
        begin = core_text.index('        if(frame->enumeration_owned) {\n')
        end = core_text.index('        int stop=frame->stop_nonzero==1', begin)
        core_text = core_text[:begin] + core_text[end:]
        begin = core_text.index('    /* Hooks are owned by accepted enumerations, including one queued before\n')
        end = core_text.index('    process->threads[session->context.slot]=NULL;\n', begin)
        core_text = core_text[:begin] + core_text[end:]
        public_text = (ROOT / core_header).read_text()
        begin = public_text.index('/* Trusted serialized BOOL enumeration, not a guest threadpool.')
        end = public_text.index('void jn_prepared_exit(', begin)
        public_text = public_text[:begin] + public_text[end:]
        backend_text = backend_text.replace('enum { ALLOCATION_CRT=1, ALLOCATION_PROCESS=2, ALLOCATION_LOCALE_ENUM=3 };',
                                            'enum { ALLOCATION_CRT=1, ALLOCATION_PROCESS=2 };')
        backend_text = backend_text.replace('    KERNEL_EXPORT(55,SetDefaultDllDirectories),\n    KERNEL_EXPORT(56,EnumSystemLocalesEx)\n',
                                            '    KERNEL_EXPORT(55,SetDefaultDllDirectories)\n')
        backend_text = backend_text.replace('#include "PreparedLocales.inc"\n', '')
        backend_text = backend_text.replace('    if(!strcmp(name,"EnumSystemLocalesEx"))return jnl_enumerate(state,cpu,first,(uint32_t)second,third,cpu->reg[9]);\n', '')
        for name, text in ((core_name, core_text), (core_header, public_text), (backend_name, backend_text), (header_name, header_text)):
            if text != (locale_before / name).read_text():
                raise ValueError('Runtime differs beyond the qualified locale additions: ' + name)

    def before_locale_digest(name):
        if locales and name in (core_name, core_header, backend_name):
            return locale_archive[name]
        return before_comparison_digest(name)

    if args.dll_search_checks:
        if not args.filesystem_checks:
            raise ValueError('DLL search admission requires its actual filesystem predecessor')
        dll_search = read(args.dll_search_checks)
        if dll_search.get('failure') or dll_search['status'] != 'PROCESS_DLL_SEARCH_AND_EXACT_CATALOG_SELECTED_NATIVE_DLL_EXECUTION_VERIFIED_NOT_GENERAL_LOADER_OR_GTA':
            raise ValueError('Real catalog-selected DLL execution and search API qualification required')
        for name, digest in dll_search['sourceSHA256'].items():
            if before_locale_digest(name) != digest:
                raise ValueError('Qualified DLL search source changed: ' + name)
        check_artifacts(args.dll_search_checks.parent, dll_search)
        dll_boundary = B7 / 'gta-filesystem-startup-v2/receipt.json'
        if sha(dll_boundary) != dll_search['originalBoundaryReceiptSHA256']:
            raise ValueError('DLL search qualification belongs to another original boundary')
        dll_before = B7 / 'dll-search-before-v1'
        dll_archive = read(dll_before / 'manifest.json')['filesSHA256']
        actual = read(dll_boundary)['sourceSHA256']
        for name in (backend_name, header_name):
            if sha(dll_before / name) != dll_archive[name] or actual[name] != dll_archive[name]:
                raise ValueError('DLL search predecessor is not the actual original runtime')
        backend_text = backend_text.replace('#include "PreparedDllSearch.inc"\n', '')
        backend_text = backend_text.replace('    KERNEL_EXPORT(54,CreateSymbolicLinkW),\n    KERNEL_EXPORT(55,SetDefaultDllDirectories)\n',
                                            '    KERNEL_EXPORT(54,CreateSymbolicLinkW)\n')
        begin = backend_text.index('    struct {\n        uint32_t flags;\n        int configured;\n')
        end = backend_text.index('    uint8_t *heap;\n', begin)
        backend_text = backend_text[:begin] + backend_text[end:]
        begin = backend_text.index('    if(!strcmp(name,"SetDefaultDllDirectories")) {\n')
        end = backend_text.index('    if(!strcmp(name,"CreateSymbolicLinkW")) {\n', begin)
        backend_text = backend_text[:begin] + backend_text[end:]
        backend_text = backend_text.replace('state->process_id || state->dll_search.configured || !jn_prepared_files_sealed(files)',
                                            'state->process_id || !jn_prepared_files_sealed(files)')
        begin = header_text.index('/* Trusted filesystem-search stage, NOT LoadLibrary/GetModuleHandle.')
        end = header_text.index('int jn_prepared_win32_program(', begin)
        header_text = header_text[:begin] + header_text[end:]
        if backend_text != (dll_before / backend_name).read_text() or header_text != (dll_before / header_name).read_text():
            raise ValueError('Runtime differs beyond independently qualified DLL-search additions')

    def filesystem_digest(name):
        if dll_search and name in (backend_name, header_name):
            return dll_archive[name]
        return before_locale_digest(name)

    if args.filesystem_checks:
        if not args.processor_checks or not args.topology_checks:
            raise ValueError('Filesystem admission requires the qualified processor/topology predecessors')
        filesystem = read(args.filesystem_checks)
        if filesystem.get('failure') or filesystem['status'] != 'REAL_WINDOWS_SYMBOLIC_LINK_STATE_AND_EXACT_PROVIDER_READS_VERIFIED_NOT_GTA_OR_LIVE_TELEGRAM':
            raise ValueError('Actual shared filesystem and Windows link adapter qualification required')
        for name, digest in filesystem['sourceSHA256'].items():
            if filesystem_digest(name) != digest:
                raise ValueError('Qualified filesystem source changed: ' + name)
        check_artifacts(args.filesystem_checks.parent, filesystem)
        filesystem_boundary = B7 / 'gta-topology-startup-v1/receipt.json'
        if sha(filesystem_boundary) != filesystem['originalBoundaryReceiptSHA256']:
            raise ValueError('Filesystem qualification belongs to another original boundary')
        filesystem_before = B7 / 'filesystem-before-v1'
        filesystem_archive = read(filesystem_before / 'manifest.json')['filesSHA256']
        prior_sources = read(filesystem_boundary)['sourceSHA256']
        for name in (backend_name, header_name):
            if sha(filesystem_before / name) != filesystem_archive[name] or prior_sources[name] != filesystem_archive[name]:
                raise ValueError('Filesystem predecessor differs from the actual original run')
        # Remove only independently qualified added regions; every remaining
        # backend/header byte must equal the real54-export predecessor.
        backend_text = backend_text.replace('#include "PreparedFiles.inc"\n', '')
        backend_text = backend_text.replace('    JNPreparedFiles *files;\n', '')
        backend_text = backend_text.replace('    KERNEL_EXPORT(53,GetLogicalProcessorInformation),\n    KERNEL_EXPORT(54,CreateSymbolicLinkW)\n',
                                            '    KERNEL_EXPORT(53,GetLogicalProcessorInformation)\n')
        for start_marker, end_marker in (
                ('static int file_path_string(', 'static int same_name('),
                ('    if(!strcmp(name,"CreateSymbolicLinkW")) {\n', '    if(!strcmp(name,"FreeLibraryWhenCallbackReturns")) {\n'),
                ('    /* This private guest volume permits link creation, never physical host\n', '    do { arc4random_buf(')):
            begin = backend_text.index(start_marker);end = backend_text.index(end_marker, begin)
            backend_text = backend_text[:begin] + backend_text[end:]
        begin = backend_text.index('int jn_prepared_win32_install_files(')
        end = backend_text.index('JNPreparedBackend jn_prepared_win32_backend(', begin)
        backend_text = backend_text[:begin] + 'void jn_prepared_win32_destroy(JNPreparedWin32 *state) { if(state) { jn_prepared_gdi_destroy(state->gdi);free(state->heap);free(state); } }\n' + backend_text[end:]
        if backend_text != (filesystem_before / backend_name).read_text():
            raise ValueError('Backend differs beyond the qualified filesystem additions')
        header_text = header_text.replace('#include "PreparedFiles.h"\n', '')
        begin = header_text.index('/* Transfer a sealed catalog/provider before the first guest API call.')
        end = header_text.index('int jn_prepared_win32_program(', begin)
        header_text = header_text[:begin] + header_text[end:]
        if header_text != (filesystem_before / header_name).read_text():
            raise ValueError('Header differs beyond qualified filesystem declarations')

    def qualified_digest(name):
        # Old qualifications keep their old source identities. Their only new
        # dependency changes are admitted above by the actual current proof.
        if filesystem and name in (backend_name, header_name):
            return filesystem_archive[name]
        return before_locale_digest(name)
    if args.topology_checks:
        if not args.processor_checks:
            raise ValueError('Topology admission requires its processor-number predecessor')
        topology = read(args.topology_checks)
        if topology.get('failure') or topology['status'] != 'SINGLE_VIRTUAL_CPU_TOPOLOGY_QUERY_COPYOUT_AND_REJECTIONS_VERIFIED_NOT_PHYSICAL_PERFORMANCE_OR_GAMEPLAY':
            raise ValueError('Qualified topology body/copy-out required')
        for name, digest in topology['sourceSHA256'].items():
            if qualified_digest(name) != digest:
                raise ValueError('Qualified topology source changed: ' + name)
        check_artifacts(args.topology_checks.parent, topology)
        topology_boundary = B7 / 'gta-processor-startup-v2/receipt.json'
        if sha(topology_boundary) != topology['originalBoundaryReceiptSHA256']:
            raise ValueError('Topology qualification belongs to another original boundary')
        topology_before = B7 / 'topology-before-v1'
        topology_archive = read(topology_before / 'manifest.json')['filesSHA256']
        if sha(topology_before / backend_name) != topology_archive[backend_name]:
            raise ValueError('Prior processor-number backend snapshot differs')
        # Remove precisely the newly qualified function and appended export.
        # Every previous backend byte must then equal the actual predecessor.
        start = backend_text.index('    if(!strcmp(name,"GetLogicalProcessorInformation")) {\n')
        end = backend_text.index('    if(!strcmp(name,"GetCurrentProcessorNumber")) {\n', start)
        backend_text = backend_text[:start] + backend_text[end:]
        anchor = '    KERNEL_EXPORT(52,GetCurrentProcessorNumber),\n    KERNEL_EXPORT(53,GetLogicalProcessorInformation)\n'
        if backend_text.count(anchor) != 1:
            raise ValueError('Topology export addition differs')
        backend_text = backend_text.replace(anchor, '    KERNEL_EXPORT(52,GetCurrentProcessorNumber)\n')
        if backend_text != (topology_before / backend_name).read_text():
            raise ValueError('Backend changed beyond qualified topology additions')
    if args.processor_checks:
        processor = read(args.processor_checks)
        if processor.get('failure') or processor['status'] != 'SINGLE_VIRTUAL_PROCESSOR_NUMBER_MAIN_WORKERS_AND_NATIVE_EXPORT_VERIFIED_NOT_PARALLELISM_OR_GAMEPLAY':
            raise ValueError('Qualified processor-number body and workers required')
        for name, digest in processor['sourceSHA256'].items():
            if topology and name == backend_name:
                if digest != topology_archive[backend_name]:
                    raise ValueError('Topology predecessor was not the qualified processor backend')
                continue
            if qualified_digest(name) != digest:
                raise ValueError('Qualified processor source changed: ' + name)
        check_artifacts(args.processor_checks.parent, processor)
        boundary_path = B7 / 'gta-callback-startup-v1/receipt.json'
        if sha(boundary_path) != processor['originalBoundaryReceiptSHA256']:
            raise ValueError('Processor qualification belongs to another original boundary')
        before = B7 / 'processor-number-before-v1'
        archive = read(before / 'manifest.json')['filesSHA256']
        if sha(before / backend_name) != archive[backend_name] or read(boundary_path)['sourceSHA256'][backend_name] != archive[backend_name]:
            raise ValueError('Prior actual-original backend differs')
        # Explicit minimal source delta: no other API, permission, resolver,
        # compiler or core change can be admitted by this option.
        expected = (before / backend_name).read_text()
        replacements = {
            '    KERNEL_EXPORT(51,FreeLibraryWhenCallbackReturns)\n':
                '    KERNEL_EXPORT(51,FreeLibraryWhenCallbackReturns),\n    KERNEL_EXPORT(52,GetCurrentProcessorNumber)\n',
            '    if(!strcmp(name,"GetSystemInfo")) {\n':
                '    if(!strcmp(name,"GetCurrentProcessorNumber")) {\n'
                '        /* Same single serialized virtual processor exposed by GetSystemInfo.\n'
                '         * Its number is zero for every guest thread, even when the native\n'
                '         * owner moves between host threads/cores. No physical speed claim.\n'
                '         * DWORD return clears the high half of RAX; LastError is unchanged. */\n'
                '        cpu->reg[0]=0;return 1;\n'
                '    }\n'
                '    if(!strcmp(name,"GetSystemInfo")) {\n',
            '        "GetModuleHandleW","GetProcAddress",NULL};\n':
                '        "GetModuleHandleW","GetProcAddress","GetCurrentProcessorNumber",NULL};\n',
        }
        for old, new in replacements.items():
            if expected.count(old) != 1:
                raise ValueError('Prior processor edit anchor differs')
            expected = expected.replace(old, new)
        if expected != backend_text:
            raise ValueError('Backend changed beyond the qualified processor-number delta')
    qualifications = {
        'callback-export-v2': 'MAPPED_WINDOWS_CALLBACK_RELEASE_ENTRY_AND_REAL_TYPED_LIFETIME_VERIFIED_NOT_GUEST_QUEUE_OR_GTA',
        'callback-code-guards-v1': 'EXACT_CODE_VERSION_EXECUTION_AND_REJECTIONS_VERIFIED_WITH_ORIGINAL_INITIAL_IMAGE_NOT_GAMEPLAY',
        'callback-startup-prefix-v1': 'ORIGINAL_64M_PREFIX_IDENTICAL_WITH_WORKER_CORE_NOT_FURTHER_STARTUP_OR_FULL_BOUNDARY',
    }
    for folder, status in qualifications.items():
        record = read(B7 / folder / 'receipt.json')
        if record.get('failure') or record['status'] != status:
            raise ValueError('Current independent qualification missing: ' + folder)
        for name, digest in record['sourceSHA256'].items():
            if processor and name == backend_name:
                if digest != archive[backend_name]:
                    raise ValueError('Historical guard/callback backend differs from the qualified predecessor')
                continue
            if qualified_digest(name) != digest:
                raise ValueError('Qualified source changed: ' + name)
        check_artifacts(B7 / folder, record)

    prior_dir = B5 / 'gta-startup-native-observer-v2'
    prior = read(prior_dir / 'receipt.json')
    if (prior.get('failure') or not prior['all41NativeBaselineStatesAndAPIsMatch'] or
            not prior['correctedEntryFirstWriteMeaningfulStateMatches'] or prior['profileDeadlineSeconds'] != 1500):
        raise ValueError('Sealed previous bounded original investigation required')
    check_artifacts(prior_dir, prior)
    prepared = B7 / 'gta-callback-code-version-v1/prepared'
    preparation = read(prepared.parent / 'receipt.json')
    manifest = read(prepared / 'manifest.json')
    old_manifest = read(B5 / 'gta-reentry-code-version-v11/prepared/manifest.json')
    if (preparation.get('failure') or
            preparation['status'] != 'BOUNDED_GTA_CODE_VERSION_SOURCE_PREPARED_WITH_LIVE_BYTE_GUARDS_NOT_EXECUTED' or
            sha(prepared / 'manifest.json') != preparation['manifestSHA256']):
        raise ValueError('Fresh exact code-window preparation required')
    for name in ('inputSHA256', 'binaryAssets', 'operations', 'executionCodeWindows'):
        if manifest[name] != old_manifest[name]:
            raise ValueError('Original data, instruction semantics or code-window provenance differs: ' + name)
    if manifest['preparedInstructionGuardVersion'] != 2:
        raise ValueError('Exact live-byte code guards required')
    for name, digest in manifest['sourceSHA256'].items():
        # The exact added core/header iterator was already compared against the
        # actual predecessor above. Prepared instruction bytes/operations keep
        # their original identities; no other preparation dependency may differ.
        if before_locale_digest(name) != digest:
            raise ValueError('Fresh preparation source changed: ' + name)
    check_artifacts(prepared, manifest, 'translationUnits')
    check_artifacts(prepared, manifest, 'binaryAssets')
    game = ROOT / 'Reports/local/gta-readiness/GTA5.exe'
    if sha(game) != prior['gameSHA256'] or sha(game) != manifest['inputSHA256']:
        raise ValueError('Original executable identity differs')
    fixtures_dir = B5 / 'startup-phase-fixtures-v1'
    fixtures = read(fixtures_dir / 'receipt.json')
    if fixtures.get('failure') or fixtures['status'] != 'ORIGINAL_POST_SCAN_FUNCTIONS_MATCH_MODELS_AND_NATIVE_WITH_ACCESS_REJECTIONS_NOT_GAMEPLAY':
        raise ValueError('Native function oracle missing')
    check_artifacts(fixtures_dir, fixtures, 'artifactSHA256')
    for name in ('Tests/PreparedStartupPhaseChecks.c', 'Tests/PreparedStartupObserver.c', 'Tests/PreparedStartupObserver.h'):
        reference = fixtures['sourceSHA256'] if name.endswith('PhaseChecks.c') else prior['sourceSHA256']
        if sha(ROOT / name) != reference[name]:
            raise ValueError('Original function/observer source changed: ' + name)

    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = [p.relative_to(ROOT).as_posix() for directory in ('jsnow/Compiler', 'jsnow/Windows')
             for p in (ROOT / directory).rglob('*') if p.is_file() and p.suffix in ('.py', '.c', '.h', '.inc', '.m')]
    names += ['Scripts/investigate_jsnow_callback_startup.py', 'Tests/PreparedStartupPhaseChecks.c',
              'Tests/PreparedStartupObserver.c', 'Tests/PreparedStartupObserver.h', 'Tests/PreparedMemoryProtectionChecks.c']
    if processor:
        names = list(dict.fromkeys([*names, *processor['sourceSHA256']]))
    if topology:
        names = list(dict.fromkeys([*names, *topology['sourceSHA256']]))
    if filesystem:
        names = list(dict.fromkeys([*names, *filesystem['sourceSHA256']]))
    if dll_search:
        names = list(dict.fromkeys([*names, *dll_search['sourceSHA256']]))
    if locales:
        names = list(dict.fromkeys([*names, *locales['sourceSHA256']]))
    if comparison:
        names = list(dict.fromkeys([*names, *comparison['sourceSHA256']]))
    if dates:
        names = list(dict.fromkeys([*names, *dates['sourceSHA256']]))
    if locale_info:
        names = list(dict.fromkeys([*names, *locale_info['sourceSHA256']]))
    if times:
        names = list(dict.fromkeys([*names, *times['sourceSHA256']]))
    if user_locale_names:
        names = list(dict.fromkeys([*names, *user_locale_names['sourceSHA256']]))
    if valid_locale_names:
        names = list(dict.fromkeys([*names, *valid_locale_names['sourceSHA256']]))
    proof = {
        'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
        'sourceSHA256': {n: sha(ROOT / n) for n in names}, 'commands': [],
        'qualificationReceiptsSHA256': {n: sha(B7 / n / 'receipt.json') for n in qualifications},
        'priorOriginalReceiptSHA256': sha(prior_dir / 'receipt.json'),
        'preparedReceiptSHA256': sha(prepared.parent / 'receipt.json'),
        'manifestSHA256': sha(prepared / 'manifest.json'), 'gameSHA256': sha(game),
        'originalFunctionReceiptSHA256': sha(fixtures_dir / 'receipt.json'),
        'originalEntryRestartedEachRun': True, 'instructionCeiling': 18000000000,
        'processDeadlineSeconds': 1500, 'targetFollowupInstructions': 100000,
        'sameOriginalOperationsAndCodeWindows': True, 'originalImagePatched': False,
        'guestCheckpointRestored': False, 'originalGuestInstructionsSkipped': 0,
        'runtimeJITAdded': False, 'phoneUsed': False, 'startupComplete': False,
        'graphicsInitialized': False, 'gameplayQualified': False, 'fpsQualified': False,
        'longSessionHeatQualified': False, 'optimizedRunSanitized': False,
    }
    if processor:
        proof['processorNumberReceiptSHA256'] = sha(args.processor_checks)
        proof['exactThreeEditBackendDeltaVerified'] = True
        proof['historicalGuardCallbackBackendSHA256'] = archive[backend_name]
        proof['guardCoreCompilerAndFixtureSourcesUnchanged'] = True
        proof['previousBoundaryReceiptSHA256'] = sha(boundary_path)
    if topology:
        proof['topologyReceiptSHA256'] = sha(args.topology_checks)
        proof['exactTopologyAdditionAndExportDeltaVerified'] = True
        proof['previousBoundaryReceiptSHA256'] = sha(topology_boundary)
    if filesystem:
        proof['filesystemReceiptSHA256'] = sha(args.filesystem_checks)
        proof['exactFilesystemBackendAndHeaderAdditionDeltaVerified'] = True
        proof['previousBoundaryReceiptSHA256'] = sha(filesystem_boundary)
    if dll_search:
        proof['dllSearchReceiptSHA256'] = sha(args.dll_search_checks)
        proof['exactDllSearchBackendHeaderAndConsumerDeltaVerified'] = True
        proof['previousBoundaryReceiptSHA256'] = sha(dll_boundary)
    if locales:
        proof['localeReceiptSHA256'] = sha(args.locale_checks)
        proof['exactLocaleCoreHeaderBackendDeltaVerified'] = True
        proof['previousBoundaryReceiptSHA256'] = sha(locale_boundary)
    if comparison:
        proof['comparisonReceiptSHA256'] = sha(args.comparison_checks)
        proof['exactComparisonBackendHeaderAndArgumentReaderDeltaVerified'] = True
        proof['previousBoundaryReceiptSHA256'] = sha(comparison_boundary)
    if dates:
        proof['dateReceiptSHA256'] = sha(args.date_checks)
        proof['exactDateBackendHeaderAndLocaleIdentityDeltaVerified'] = True
        proof['previousBoundaryReceiptSHA256'] = sha(date_boundary)
    if locale_info:
        proof['localeInfoReceiptSHA256'] = sha(args.locale_info_checks)
        proof['exactLocaleInfoBackendDeltaVerified'] = True
        proof['previousBoundaryReceiptSHA256'] = sha(info_boundary)
    if times:
        proof['timeReceiptSHA256'] = sha(args.time_checks)
        proof['exactTimeBackendHeaderDeltaVerified'] = True
        proof['previousBoundaryReceiptSHA256'] = sha(time_boundary)
    if user_locale_names:
        proof['userLocaleNameReceiptSHA256'] = sha(args.user_locale_name_checks)
        proof['exactUserNameBackendAndCanonicalProfileDeltaVerified'] = True
        proof['previousBoundaryReceiptSHA256'] = sha(user_name_boundary)
    if valid_locale_names:
        proof['validLocaleNameReceiptSHA256']=sha(args.valid_locale_name_checks)
        proof['exactValidNameThreeEditBackendDeltaVerified']=True
        proof['previousBoundaryReceiptSHA256']=sha(valid_name_boundary)
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as stream:
        stream.write('\nJSNOW CALLBACK ORIGINAL INVESTIGATION sole sequential lane ' + out.name + '\n')

    def run(command, label, timeout=300):
        command = list(map(str, command))
        proof['commands'].append(command)
        # Retain progress during the long original run; do not buffer it in RAM.
        with (out / (label + '.log')).open('w') as stdout, (out / (label + '-stderr.log')).open('w') as stderr:
            result = subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=timeout)
        result.check_returncode()
        return (out / (label + '.log')).read_text()

    def save():
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')

    try:
        for name in names:
            destination = out / 'sources' / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((ROOT / name).read_bytes())
        harness = out / 'OwnedStartupProfile.c'
        harness.write_bytes((prior_dir / harness.name).read_bytes())
        if sha(harness) != prior['copiedHarnessSHA256']:
            raise ValueError('Sealed bounded harness changed')
        proof['copiedHarnessSHA256'] = sha(harness)
        windows = out / 'sources/jsnow/Windows'
        tests = out / 'sources/Tests'
        flags = ['-std=c11', '-O3', '-flto=thin', '-Wall', '-Wextra', '-Werror', '-I', windows, '-I', tests]
        proof['compiler'] = run(['xcrun', 'clang', '--version'], 'compiler')
        reuse = args.reuse_translation_build.resolve() if args.reuse_translation_build else None
        if reuse:
            reused = read(reuse / 'receipt.json')
            if (reused.get('failure') or reused['status'] != 'CURRENT_CALLBACK_BACKEND_ORIGINAL_NATIVE_STARTUP_OBSERVED_FOR_INVESTIGATION_NOT_GAMEPLAY' or
                    reused['manifestSHA256'] != proof['manifestSHA256'] or reused['compiler'] != proof['compiler'] or
                    reused['optimizedFunctionChecks'] != fixtures['nativeResult']):
                raise ValueError('Sealed unchanged prepared-object qualification required')
            dependencies = [n for n in proof['sourceSHA256'] if n.startswith('jsnow/Compiler/') or
                            (n.startswith('jsnow/Windows/') and Path(n).suffix == '.h')]
            for name in dependencies:
                if (reused['sourceSHA256'].get(name) != proof['sourceSHA256'][name] or
                        sha(reuse / 'sources' / name) != proof['sourceSHA256'][name]):
                    raise ValueError('Reused native-unit dependency differs: ' + name)
            proof['reusedTranslationBuildReceiptSHA256'] = sha(reuse / 'receipt.json')
            proof['reusedTranslationObjectsSHA256'] = {}
        objects = []
        for name in manifest['translationUnits']:
            source = prepared / name
            obj = (reuse or out) / (source.stem + '.o')
            options = ['-Wa,-I' + str(prepared)] if source.suffix == '.S' else [*flags, '-Djn_prepared_budget=jn_startup_observed_budget']
            if reuse:
                old_flags = [str(reuse / 'sources/jsnow/Windows') if str(x) == str(windows) else
                             str(reuse / 'sources/Tests') if str(x) == str(tests) else str(x) for x in options]
                command = ['xcrun', 'clang', *old_flags, '-c', str(source), '-o', str(obj)]
                if command not in reused['commands'] or reused['artifactsSHA256'].get(obj.name) != sha(obj):
                    raise ValueError('Reused native-unit compiler command or object differs: ' + name)
                proof['reusedTranslationObjectsSHA256'][str(obj)] = sha(obj)
            else:
                run(['xcrun', 'clang', *options, '-c', source, '-o', obj], source.stem + '-build')
            objects.append(obj)
        phase = out / 'phase-checks'
        run(['xcrun', 'clang', *flags, tests / 'PreparedStartupPhaseChecks.c', *objects, '-o', phase], 'phase-build')
        proof['optimizedFunctionChecks'] = json.loads(run([phase, fixtures_dir / 'cases.bin'], 'phase-checks'))
        if proof['optimizedFunctionChecks'] != fixtures['nativeResult']:
            raise ValueError('Current native functions differ from independent CPU cases')
        guards = out / 'memory-guards'
        run(['xcrun', 'clang', *flags, tests / 'PreparedMemoryProtectionChecks.c', windows / 'PreparedPE.c', '-o', guards], 'guard-build')
        proof['optimizedGuardChecks'] = json.loads(run([guards], 'memory-guards'))
        for name in ('permissionChangesReal', 'reservedGapAtomicity', 'nxEnforced', 'staleCodeRejected', 'sessionIsolation'):
            if not proof['optimizedGuardChecks'].get(name):
                raise ValueError('Required optimized guard check failed: ' + name)
        host = out / 'owned-startup'
        services = [windows / name for name in ('PreparedPE.c', 'PreparedWin32.c', 'PreparedGDI.c', 'PreparedBackendRouter.c', 'PreparedText.m')]
        run(['xcrun', 'clang', *flags, *objects, *services, harness, tests / 'PreparedStartupObserver.c',
             '-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation', '-pthread', '-o', host], 'host-build')
        proof['hostSHA256'] = sha(host)
        save()
        for label, command, timeout in (
                ('baseline', [host, 'GTA5.exe', '64000000', '62667186'], 60),
                ('first-write', [host, 'GTA5.exe', '1600000000', '4096', '58072301', '585', '0'], 600)):
            start = time.monotonic()
            result = json.loads(run(command, label, timeout))
            proof[label + 'ElapsedSeconds'] = time.monotonic() - start
            reference = read(prior_dir / (label + '.log'))
            if result != reference:
                proof['comparisonDifferingFields'] = [key for key in result.keys() | reference.keys() if result.get(key) != reference.get(key)]
                raise ValueError('Entire original recorded state differs: ' + label)
            proof[label + 'EntireRecordedStateMatches'] = True
            proof[label + 'Result'] = result
            save()
        first = proof['first-writeResult']
        projection = proof['first-writeElapsedSeconds'] * proof['instructionCeiling'] / first['nativeInstructions']
        proof['linearTimeProjectionForCapSeconds'] = projection
        if projection > 1440:
            raise ValueError('Measured timing does not fit the unchanged investigation deadline')
        save()
        start = time.monotonic()
        proof['result'] = json.loads(run([host, 'GTA5.exe', '18000000000', '58895291', '58895291', '1485', '100000'], 'reentry', 1500))
        proof['reentryElapsedSeconds'] = time.monotonic() - start
        result = proof['result']
        if result['nativeInstructions'] > proof['instructionCeiling'] or result['interpreterInstructions']:
            raise ValueError('Original instruction bounds or native execution violated')
        if result['observationTargetReached'] and result['targetInstructions'] != prior['result']['targetInstructions']:
            raise ValueError('Original complete-rewrite instruction prefix changed')
        proof['postEntryNativeInstructions'] = (result['nativeInstructions'] - result['targetInstructions']
                                               if result['observationTargetReached'] else None)
        previous_result = read(valid_name_boundary)['result'] if valid_locale_names else read(user_name_boundary)['result'] if user_locale_names else read(time_boundary)['result'] if times else read(info_boundary)['result'] if locale_info else read(date_boundary)['result'] if dates else read(comparison_boundary)['result'] if comparison else read(locale_boundary)['result'] if locales else read(dll_boundary)['result'] if dll_search else read(filesystem_boundary)['result'] if filesystem else read(topology_boundary)['result'] if topology else read(boundary_path)['result'] if processor else prior['result']
        proof['previousBoundary'] = {name: previous_result[name] for name in ('nativeInstructions', 'apiCalls', 'resumeAddress', 'missingFunction')}
        for name, digest in proof['sourceSHA256'].items():
            if sha(ROOT / name) != digest:
                raise ValueError('Source changed during investigation: ' + name)
        check_artifacts(prepared, manifest, 'translationUnits')
        check_artifacts(prepared, manifest, 'binaryAssets')
        for name, digest in proof.get('reusedTranslationObjectsSHA256', {}).items():
            if sha(Path(name)) != digest:
                raise ValueError('Reused native object changed during observation: ' + name)
        if sha(game) != proof['gameSHA256']:
            raise ValueError('Original executable changed during observation')
        if result['observationWallLimitReached'] and not result['observationTargetReached']:
            proof['status'] = 'ORIGINAL_DIAGNOSTIC_WALL_LIMIT_BEFORE_REENTRY_NOT_COMPATIBILITY_RESULT'
            proof['genuineProgressBeyondPreviousBoundary'] = False
        else:
            proof['status'] = 'CURRENT_CALLBACK_BACKEND_ORIGINAL_NATIVE_STARTUP_OBSERVED_FOR_INVESTIGATION_NOT_GAMEPLAY'
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        proof['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        proof['artifactsSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p != out / 'receipt.json'}
        save()
        with lane.open('a') as stream:
            stream.write('JSNOW CALLBACK ORIGINAL INVESTIGATION DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({name: proof[name] for name in ('status', 'postEntryNativeInstructions', 'reentryElapsedSeconds')}))


if __name__ == '__main__':
    main()
