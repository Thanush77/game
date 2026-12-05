"""Independent cryptography oracle for the native OpenSSL pairing bridge."""
import ctypes as c
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID

LIBRARY = Path(sys.argv.pop(1)).resolve()
lib = c.CDLL(str(LIBRARY))
pointer = c.POINTER(c.c_ubyte)
for name, args, result in [
    ("HallowPairIdentityCreate", [], c.c_void_p),
    ("HallowPairIdentityFree", [c.c_void_p], None),
    ("HallowPairIdentityExport", [c.c_void_p,c.c_int,c.c_char_p,pointer,c.c_size_t,c.POINTER(c.c_size_t)], c.c_int),
    ("HallowPairIdentityImport", [pointer,c.c_size_t,c.c_char_p], c.c_void_p),
    ("HallowPairSign", [c.c_void_p,pointer,c.c_size_t,pointer,c.c_size_t,c.POINTER(c.c_size_t)], c.c_int),
    ("HallowPairVerify", [pointer,c.c_size_t,pointer,c.c_size_t,pointer,c.c_size_t], c.c_int),
    ("HallowPairCertificate", [pointer,c.c_size_t,pointer,c.c_size_t,c.POINTER(c.c_size_t),pointer,c.c_size_t,c.POINTER(c.c_size_t)], c.c_int),
    ("HallowPairAES", [pointer,c.c_size_t,pointer,c.c_size_t,pointer,c.c_size_t,c.c_int], c.c_int),
]:
    function = getattr(lib, name); function.argtypes = args; function.restype = result


def array(value): return (c.c_ubyte * len(value)).from_buffer_copy(value)


class PairCryptoTests(unittest.TestCase):
    def setUp(self):
        self.identity = lib.HallowPairIdentityCreate(); self.assertTrue(self.identity)
    def tearDown(self): lib.HallowPairIdentityFree(self.identity)
    def exported(self, kind, password=b"fixture-only"):
        output = (c.c_ubyte * 16384)(); used = c.c_size_t()
        self.assertEqual(lib.HallowPairIdentityExport(self.identity,kind,password,output,len(output),c.byref(used)),1)
        return bytes(output[:used.value])
    def test_certificate_and_rsa_signature_match_independent_library(self):
        pem = self.exported(0); cert = x509.load_pem_x509_certificate(pem)
        self.assertEqual(self.exported(1),cert.public_bytes(serialization.Encoding.DER))
        data = b"real independent challenge"; signed = (c.c_ubyte * 512)(); used = c.c_size_t()
        self.assertEqual(lib.HallowPairSign(self.identity,array(data),len(data),signed,len(signed),c.byref(used)),1)
        signature = bytes(signed[:used.value])
        cert.public_key().verify(signature,data,padding.PKCS1v15(),hashes.SHA256())
        der = (c.c_ubyte * 16384)(); sig = (c.c_ubyte * 512)(); dn = c.c_size_t(); sn = c.c_size_t()
        self.assertEqual(lib.HallowPairCertificate(array(pem),len(pem),der,len(der),c.byref(dn),sig,len(sig),c.byref(sn)),1)
        self.assertEqual(bytes(sig[:sn.value]),cert.signature)
    def test_pkcs12_restore_correct_password_only(self):
        bundle = self.exported(2); key, cert, _ = pkcs12.load_key_and_certificates(bundle,b"fixture-only")
        self.assertEqual(key.public_key().public_numbers(),cert.public_key().public_numbers())
        restored = lib.HallowPairIdentityImport(array(bundle),len(bundle),b"fixture-only")
        self.assertTrue(restored); lib.HallowPairIdentityFree(restored)
        self.assertFalse(lib.HallowPairIdentityImport(array(bundle),len(bundle),b"wrong"))
        self.assertFalse(lib.HallowPairIdentityImport(array(bundle+b"x"),len(bundle)+1,b"fixture-only"))
    def test_aes_protocol_vector_and_bounds(self):
        key=bytes.fromhex("2b7e151628aed2a6abf7158809cf4f3c")
        plain=bytes.fromhex("6bc1bee22e409f96e93d7e117393172a")
        expected=bytes.fromhex("3ad77bb40d7a3660a89ecaf32466ef97")
        output=(c.c_ubyte * 16)()
        self.assertEqual(lib.HallowPairAES(array(key),16,array(plain),16,output,16,1),1)
        self.assertEqual(bytes(output),expected)
        self.assertEqual(lib.HallowPairAES(array(key),16,array(expected),16,output,16,0),1)
        self.assertEqual(bytes(output),plain)
        for key_size,size,capacity in [(15,16,16),(16,15,16),(16,16,15),(16,0,16),(16,4097,16)]:
            self.assertEqual(lib.HallowPairAES(array(key),key_size,array(plain),size,output,capacity,1),0)
    def test_rejects_tampering_and_expired_or_weak_server_certificate(self):
        for bits,expired in [(2048,False),(2048,True),(1024,False)]:
            key=rsa.generate_private_key(public_exponent=65537,key_size=bits)
            subject=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"Synthetic game worker")]); now=datetime.now(timezone.utc)
            cert=(x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key())
                  .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(days=3))
                  .not_valid_after(now+timedelta(days=-1 if expired else 3)).sign(key,hashes.SHA256()))
            pem=cert.public_bytes(serialization.Encoding.PEM); data=b"independent server secret"
            signature=key.sign(data,padding.PKCS1v15(),hashes.SHA256())
            result=lib.HallowPairVerify(array(pem),len(pem),array(data),len(data),array(signature),len(signature))
            self.assertEqual(result,1 if bits==2048 and not expired else 0)
            bad=bytes([signature[0]^1])+signature[1:]
            self.assertEqual(lib.HallowPairVerify(array(pem),len(pem),array(data),len(data),array(bad),len(bad)),0)
    def test_short_export_or_bad_pem_has_no_success_length(self):
        output=(c.c_ubyte * 1)(); used=c.c_size_t(999)
        self.assertEqual(lib.HallowPairIdentityExport(self.identity,0,b"",output,1,c.byref(used)),0); self.assertEqual(used.value,0)
        dn=c.c_size_t(999); sn=c.c_size_t(999)
        self.assertEqual(lib.HallowPairCertificate(array(b"not a certificate"),17,output,1,c.byref(dn),output,1,c.byref(sn)),0)
        self.assertEqual((dn.value,sn.value),(0,0))


if __name__ == "__main__": unittest.main(verbosity=2)
