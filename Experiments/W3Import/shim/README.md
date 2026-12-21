# Boost stand-ins for the vendored innoextract code

innoextract (ThirdParty/innoextract, zlib licence) is written against Boost. The phone build has no Boost, so these
headers provide only the few pieces its setup/, crypto/, loader/ and util/ code uses, on top of the C++ standard library.
They are not Boost and do not try to be complete.
