"""Consume the independently qualified bounded offline window profile.

The old 513-window profile remains historical input. This new opt-in changes
only PreparePE's offline validation capacity, never execution permissions,
instruction effects, byte limits or native safety bounds.
"""
from pathlib import Path
import check_jsnow_constructor_batch_model as core

ROOT, BASE, sha = core.ROOT, core.BASE, core.sha
PROFILE_SOURCE = 'Scripts/qualify_jsnow_initializer_capacity_profile.py'
CAPACITY_SOURCE = 'Scripts/jsnow_initializer_capacity_profile.py'
PROFILE_STATUS = 'BOUNDED_INITIALIZER_WINDOW_CAPACITY_DEFAULTS_AND_BOUNDARIES_QUALIFIED_NOT_GAMEPLAY'
PROFILE_METADATA = dict(schema='jsnow.bounded-initializer-window-profile/1', maximumWindows=1024,
                        previousWindowCapacity=513, defaultLimitsUnchanged=True, runtimeLimitsChanged=False)
LEGACY_METADATA = dict(schema='jsnow.additional-initializer-window-profile/1', maximumWindows=513,
                       addedWindowCapacity=1, defaultLimitsUnchanged=True, runtimeLimitsChanged=False)
CONSUMED = ('PreparePE.py','CompileBlocks.py','PrepareInstructions.py','PrepareVectorInstructions.py',
            'PrepareFloatingInstructions.py','PEMetadata.py','PEImageStorage.py','PartitionPrepared.py','PreparedUnits.py')
PROOF_SHA256 = '194019eff327465de9f152406b98d36a766a155d0f5b47556b2711d5bc3a92fc'
QUALIFIER_SHA256 = '3b1ea0ce0fdbe1506404a4dbda4d4d3641b90c565954d2c85d39ce33aa687f68'


def window_profile(proof, path, parent_manifest):
    path = Path(path).resolve(); path.relative_to(BASE)
    assert path == BASE/'initializer-capacity-profile-qualified-v1/receipt.json'
    assert sha(path) == PROOF_SHA256
    core.verify_files(path.parent, proof)
    assert proof['schema'] == PROFILE_METADATA['schema'] and proof['status'] == PROFILE_STATUS
    assert (proof['maximumWindows'],proof['maximumWindowBytes'],proof['maximumCapturedBytes'],
            proof['maximumRoots'],proof['maximumStaticInstructions']) == (1024,4096,2097152,8192,131072)
    assert proof['sourceSHA256'][PROFILE_SOURCE] == sha(ROOT/PROFILE_SOURCE) == QUALIFIER_SHA256
    parent = BASE/'initializer-window-profile-qualified-v1/compiler-tree'
    tree = Path(proof['compilerTree']).resolve(); tree.relative_to(path.parent)
    assert tree == path.parent/'compiler-tree' and Path(proof['parentCompilerTree']).resolve() == parent
    assert proof['parentProfileProofSHA256'] == 'd35b2e152d053885c2033b582fafac0b3de4c95351b646e4cc30d6b9c5329852'
    old, new = proof['parentCompilerModuleSHA256'], proof['candidateCompilerModuleSHA256']
    assert set(old) == set(new) == {'jsnow/Compiler/'+n for n in CONSUMED}
    assert [n for n in old if old[n] != new[n]] == ['jsnow/Compiler/PreparePE.py']
    for n in old:
        assert sha(parent/n) == old[n] == parent_manifest['sourceSHA256'][n]
        assert sha(tree/n) == new[n]
    assert proof['parentPreparePESHA256'] == old['jsnow/Compiler/PreparePE.py'] == '1c2f834428d2fedb1dba6b1022d3ba3d4f0f0760d02a4cafc17a73cbfb799b75'
    assert proof['candidatePreparePESHA256'] == new['jsnow/Compiler/PreparePE.py']
    old_tree, new_tree = proof['parentTreeSHA256'], proof['candidateTreeSHA256']
    assert set(old_tree) == set(new_tree) and [n for n in old_tree if old_tree[n] != new_tree[n]] == ['jsnow/Compiler/PreparePE.py']
    for n in old_tree:
        assert sha(parent/n) == old_tree[n] and sha(tree/n) == new_tree[n]
    assert parent_manifest['additionalInitializerWindowProfile'] == LEGACY_METADATA
    assert parent_manifest['constructorIntakeStaticProfile']['maximumWindows'] == 513
    assert 'boundedInitializerWindowsProfile' not in parent_manifest
    assert proof['evidenceSHA256'][str((BASE/'gta-scalar-object-startup-v2/receipt.json').relative_to(ROOT))] == '6c28e4c1d59383c5c8db5b0236511cd77f542200e8f7a2b4f6fe24e4d643bfe6'
    assert proof['evidenceSHA256'][str((BASE/'gta-observed-scalar-object-code-v1/receipt.json').relative_to(ROOT))] == '0618bad6ecf25ee6086bf282dbef476be225839d1b52523d13008508156684ea'
    assert all(proof[n] is True for n in ('default512Unchanged','legacy513Unchanged',
        'defaultManifestUnchangedExceptPreparePEHash','opted1024Accepted','over1025Rejected',
        'all1024OwnedBodiesByteGuarded','legacyProfileMetadataUnchanged','onlyPreparePEChanged'))
    assert proof['rejectedControls'] == sum(r.get('rejected') is True for r in proof['checks']) == 18
    checks = {r['case']:r for r in proof['checks']}; assert len(checks) == len(proof['checks'])
    assert checks['513-parent']['windows'] == checks['513-candidate']['windows'] == 513
    assert checks['1024-opted-in']['windows'] == 1024 and checks['1024-opted-in']['accepted']
    assert checks['1025-reject']['rejected'] and checks['514-without-new-opt-in']['rejected']
    assert proof['geometry'] == dict(previousWindows=513,previousCompleteSpanMinimum=513,
        candidateCompleteSpanMinimum=514,previousCapturedBytes=1695901,addedCapturedBytes=26,
        candidateCapturedBytes=1695927,capturedByteHeadroom=401225,gapsInvented=0,
        previousSourceBytesRemoved=0,runtimeLimitsChanged=False)
    assert all(proof[n] is False for n in ('runtimeChanged','nativeExecutionPerformed',
        'activeCompilerChanged','phoneUsed','gameplayQualified'))
    return tree
