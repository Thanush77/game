# SPDX-License-Identifier: GPL-3.0-or-later
"""Conservative static image bindings, never a global texture-name search.

An embedded Texture object is identified by the actual parameter pointer in
the same resource. A TextureRef may resolve in its original archetype's YTD.
Unrecovered parents, resident dictionaries and HD replacements are explicit
gaps. Choosing an image here does not implement the original shader.
"""
from rage_fxc_effect import name_hash
from rpf_archive import require


def dictionary_chain(start, parents):
    chain, seen = [], set()
    while start:
        require(start not in seen and len(chain) < 64, 'scene-dictionary-cycle-or-depth')
        seen.add(start); chain.append(start); start = parents.get(start,0)
    return chain


def select_texture(parameter, embedded, dictionary, *, parent_dictionaries=(), high_detail=()):
    """Return (candidate, basis), or (None, reason). Candidates include catalog
    fields; only decoded candidates have a uri. Unsupported selected formats
    stay selected, so a caller cannot substitute another resource's image.
    """
    require(parameter.texture_name is not None and not parameter.texture_is_null,
            'scene-texture-parameter')
    name = parameter.texture_name.casefold()
    # Only a caller-verified original YMF binding may add these dictionaries.
    # The original hierarchy checks the asset HD dictionary before its YTD HD.
    for catalog in high_detail:
        matches = [t for t in catalog if t['name'].casefold() == name]
        require(len(matches) <= 1, 'scene-ambiguous-hd-dictionary')
        if matches:
            require(matches[0]['nameHash'] == name_hash(parameter.texture_name), 'scene-texture-name-hash')
            return matches[0], 'original manifest high-detail texture dictionary'
    direct = [t for t in embedded if t['address'] == parameter.address]
    require(len(direct) <= 1, 'scene-ambiguous-embedded-pointer')
    if direct:
        require(direct[0]['name'].casefold() == name, 'scene-embedded-pointer-name')
        return direct[0], 'original embedded texture pointer'
    for index,catalog in enumerate([dictionary,*parent_dictionaries]):
        named = [t for t in catalog if t['name'].casefold() == name]
        require(len(named) <= 1, 'scene-ambiguous-bound-dictionary')
        if named:
            require(named[0]['nameHash'] == name_hash(parameter.texture_name), 'scene-texture-name-hash')
            return named[0], 'original parent texture dictionary' if index else 'original archetype texture dictionary'
    return None, 'not in direct embedded pointer or recovered archetype dictionary; parent/resident lookup unresolved'
