"""Reapply sealed partial-coverage stops after normal production discovery."""
from jsnow_preparation_scope import semantic

def restore(decoded,previous):
    result=dict(decoded);seen=[]
    for key,old in previous.items():
        if not old.get('preparationScopeStop'):continue
        at=int(key)
        if at not in decoded:raise ValueError('inherited scope node missing')
        candidate=dict(decoded[at]);candidate.update(control='unsupported',successors=[],preparationScopeStop=True)
        if semantic(candidate)!=semantic(old):raise ValueError('inherited scope bytes/guard/metadata changed')
        result[at]=candidate;seen.append(at)
    return result,sorted(seen)
