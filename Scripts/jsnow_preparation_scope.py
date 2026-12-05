"""Restrict an already decoded partial graph; never grant code or change semantics.

Production discovery runs first with its normal original graph, windows, decoder
and limits. Retained operations must match exactly. Only named new entry nodes
are converted to explicit unsupported stops; their bytes/guards are retained.
"""
def semantic(op):
    return {k:v for k,v in op.items()if k!='codeWindowSHA256'}

def restrict(decoded, previous, admitted, blocked):
    old={int(k):v for k,v in previous.items()};admitted=set(admitted);blocked=set(blocked)
    if blocked & (set(old)|admitted):raise ValueError('scope stop overlaps retained/admitted operation')
    keep=set(old)|admitted|blocked
    if not keep <= set(decoded):raise ValueError('required scope node absent from production discovery')
    for at,op in old.items():
        if at not in admitted and semantic(op)!=semantic(decoded[at]):raise ValueError('retained operation changed')
    result={at:dict(decoded[at])for at in keep}
    for at in blocked:
        result[at].update(control='unsupported',successors=[],preparationScopeStop=True)
    for at,op in result.items():
        if any(v not in result for v in op['successors']):raise ValueError('unclosed retained/admitted edge')
        if not isinstance(op.get('bytes'),str) or not op['bytes']:raise ValueError('guard bytes required')
        if 'guardExpectedBytes'in op and op['guardExpectedBytes']!=op['bytes']:raise ValueError('guard differs from decoded bytes')
    return result,dict(productionDiscoveredInstructions=len(decoded),keptInstructions=len(result),
        discardedOnlyNewInstructions=len(set(decoded)-keep),explicitNewScopeStops=sorted(blocked),
        originalDiscoveryAndBoundsUnchanged=True,priorSupportedSemanticsUnchanged=True,
        excludedCalleeBytesAndGuardsRetained=True)
