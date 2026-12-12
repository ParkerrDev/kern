// External evaluator. All cryptographic operations go through OpenSSL EVP.
#include <openssl/core_names.h>
#include <openssl/err.h>
#include <openssl/evp.h>
#include <openssl/provider.h>
#include <openssl/rand.h>
#include <openssl/x509.h>

#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using Bytes = std::vector<unsigned char>;
template<class T, void (*Release)(T *)>
using Handle = std::unique_ptr<T, decltype(Release)>;
using Key = Handle<EVP_PKEY, EVP_PKEY_free>;
using Operation = Handle<EVP_PKEY_CTX, EVP_PKEY_CTX_free>;
using Signature = Handle<EVP_MD_CTX, EVP_MD_CTX_free>;
using Library = Handle<OSSL_LIB_CTX, OSSL_LIB_CTX_free>;
constexpr char properties[] = "provider=default";

void require(bool ok, const char *why) {
    if (!ok) throw std::runtime_error(why);
}

struct Secret {
    std::array<unsigned char, 32> value{};
    ~Secret() { OPENSSL_cleanse(value.data(), value.size()); }
    bool same(const Secret &other) const {
        return CRYPTO_memcmp(value.data(), other.value.data(), value.size()) == 0;
    }
};

uint32_t word() {
    uint32_t n;
    require(std::fread(&n, 4, 1, stdin) == 1, "short integer");
    return n;
}

Bytes field(size_t maximum = 65536) {
    const size_t n = word();
    require(n <= maximum, "input exceeds field limit");
    Bytes data(n);
    if (n) require(std::fread(data.data(), 1, n, stdin) == n, "short field");
    return data;
}

Key generate(const char *name, Bytes seed = {}, OSSL_LIB_CTX *library = nullptr) {
    Operation op(EVP_PKEY_CTX_new_from_name(library, name, properties), EVP_PKEY_CTX_free);
    require(op && EVP_PKEY_keygen_init(op.get()) == 1, "keygen setup");
    // Only the published key-generation test cases pass a seed.
    if (!seed.empty()) {
        OSSL_PARAM params[] = {
            OSSL_PARAM_construct_octet_string("seed", seed.data(), seed.size()),
            OSSL_PARAM_construct_end()
        };
        require(EVP_PKEY_CTX_set_params(op.get(), params) == 1, "keygen vector parameters");
    }
    EVP_PKEY *raw = nullptr;
    const int code = EVP_PKEY_generate(op.get(), &raw);
    Key key(raw, EVP_PKEY_free);
    if (library) {
        require(code <= 0 && !key, "generated key without entropy");
        ERR_clear_error();
    } else {
        require(code == 1 && key, "key generation");
    }
    return key;
}

void no_entropy(const char *name) {
    // A private context has no entropy bytes in its TEST-RAND source.
    Library isolated(OSSL_LIB_CTX_new(), OSSL_LIB_CTX_free);
    require(isolated && RAND_set_seed_source_type(isolated.get(), "TEST-RAND", properties) == 1,
            "test-only entropy source unavailable");
    Secret sample;
    require(RAND_priv_bytes_ex(isolated.get(), sample.value.data(), 32, 0) != 1,
            "test entropy source unexpectedly available");
    ERR_clear_error();
    generate(name, {}, isolated.get());
    // The production context must still supply fresh bytes.
    require(RAND_priv_bytes_ex(nullptr, sample.value.data(), 32, 0) == 1,
            "empty source leaked outside the test context");
}

size_t length(EVP_PKEY *key, const char *field) {
    size_t n = 0;
    require(EVP_PKEY_get_octet_string_param(key, field, nullptr, 0, &n) == 1 && n > 0,
            "key component length");
    return n;
}

// Private component export is used only for published ACVP deterministic keys.
Bytes component(EVP_PKEY *key, const char *field) {
    Bytes out(length(key, field));
    size_t n = 0;
    require(EVP_PKEY_get_octet_string_param(key, field, out.data(), out.size(), &n) == 1 &&
            n == out.size(), "key component export");
    return out;
}

Key import_key(const char *name, Bytes &data, bool priv = false) {
    Operation op(EVP_PKEY_CTX_new_from_name(nullptr, name, properties), EVP_PKEY_CTX_free);
    require(op && EVP_PKEY_fromdata_init(op.get()) == 1, "import setup");
    const char *parameter = priv ? OSSL_PKEY_PARAM_PRIV_KEY : OSSL_PKEY_PARAM_PUB_KEY;
    OSSL_PARAM params[] = {
        OSSL_PARAM_construct_octet_string(parameter, data.data(), data.size()),
        OSSL_PARAM_construct_end()
    };
    EVP_PKEY *raw = nullptr;
    int rc = EVP_PKEY_fromdata(op.get(), &raw, priv ? EVP_PKEY_KEYPAIR : EVP_PKEY_PUBLIC_KEY,
                               params);
    Key key(raw, EVP_PKEY_free);
    if (rc <= 0) {
        key.reset();
        ERR_clear_error();
    }
    return key;
}

bool public_encoding(EVP_PKEY *pub) {
    const int size = i2d_PUBKEY(pub, nullptr);
    require(size > 0, "public DER size");
    Bytes der(size);
    unsigned char *write = der.data();
    require(i2d_PUBKEY(pub, &write) == size, "DER conversion");
    const unsigned char *read = der.data();
    Key valid(d2i_PUBKEY_ex(nullptr, &read, size, nullptr, properties), EVP_PKEY_free);
    require(valid && read == der.data() + size, "DER import control");
    der[0] = 0xff;
    read = der.data();
    Key invalid(d2i_PUBKEY_ex(nullptr, &read, size, nullptr, properties), EVP_PKEY_free);
    ERR_clear_error();
    return !invalid;
}

Bytes sign(EVP_PKEY *key, const Bytes &message) {
    Signature ctx(EVP_MD_CTX_new(), EVP_MD_CTX_free);
    require(ctx && EVP_DigestSignInit_ex(ctx.get(), nullptr, nullptr, nullptr,
                                         properties, key, nullptr) == 1, "signing setup");
    size_t n = 0;
    require(EVP_DigestSign(ctx.get(), nullptr, &n, message.data(), message.size()) == 1,
            "signature size");
    Bytes sig(n);
    require(EVP_DigestSign(ctx.get(), sig.data(), &n, message.data(), message.size()) == 1,
            "signing");
    sig.resize(n);
    return sig;
}

bool verify(EVP_PKEY *key, const Bytes &message, const Bytes &signature, Bytes context = {}) {
    Signature ctx(EVP_MD_CTX_new(), EVP_MD_CTX_free);
    OSSL_PARAM params[] = {
        OSSL_PARAM_construct_octet_string(OSSL_SIGNATURE_PARAM_CONTEXT_STRING,
                                          context.data(), context.size()),
        OSSL_PARAM_construct_end()
    };
    require(ctx && EVP_DigestVerifyInit_ex(ctx.get(), nullptr, nullptr, nullptr,
            properties, key, context.empty() ? nullptr : params) == 1, "verification setup");
    const int rc = EVP_DigestVerify(ctx.get(), signature.data(), signature.size(),
                                    message.data(), message.size());
    require(rc == 0 || rc == 1, "verification API error");
    ERR_clear_error();
    return rc == 1;
}

Bytes encapsulate(EVP_PKEY *pub, Secret &secret, Bytes test_input = {}) {
    Operation op(EVP_PKEY_CTX_new_from_pkey(nullptr, pub, properties), EVP_PKEY_CTX_free);
    OSSL_PARAM params[] = {
        OSSL_PARAM_construct_octet_string(OSSL_KEM_PARAM_IKME, test_input.data(), test_input.size()),
        OSSL_PARAM_construct_end()
    };
    require(op && EVP_PKEY_encapsulate_init(op.get(), test_input.empty() ? nullptr : params) == 1,
            "encapsulation setup");
    size_t n = 0, len = 0;
    require(EVP_PKEY_encapsulate(op.get(), nullptr, &n, nullptr, &len) == 1 &&
            len == secret.value.size() && n > 0, "KEM sizes");
    Bytes cipher(n);
    require(EVP_PKEY_encapsulate(op.get(), cipher.data(), &n, secret.value.data(), &len) == 1 &&
            len == secret.value.size() && n == cipher.size(), "encapsulation");
    return cipher;
}

bool decapsulate(EVP_PKEY *key, const Bytes &cipher, Secret &secret) {
    Operation op(EVP_PKEY_CTX_new_from_pkey(nullptr, key, properties), EVP_PKEY_CTX_free);
    require(op && EVP_PKEY_decapsulate_init(op.get(), nullptr) == 1, "decapsulation setup");
    size_t n = secret.value.size();
    const int rc = EVP_PKEY_decapsulate(op.get(), secret.value.data(), &n, cipher.data(), cipher.size());
    ERR_clear_error();
    return rc == 1 && n == secret.value.size();
}

size_t local_kem(EVP_PKEY *key, EVP_PKEY *pub) {
    Secret a, b, rejected, repeat;
    Bytes c = encapsulate(pub, a);
    require(decapsulate(key, c, b) && a.same(b), "KEM secret mismatch");
    c[0] ^= 1;
    require(decapsulate(key, c, rejected) && !rejected.same(a) &&
            decapsulate(key, c, repeat) && repeat.same(rejected), "implicit rejection");
    c[0] ^= 1;
    const size_t n = c.size();
    c.push_back(0);
    require(!decapsulate(key, c, b), "accepted long ciphertext");
    c.resize(n - 1);
    require(!decapsulate(key, c, b), "accepted short ciphertext");
    return n;
}

size_t local_signature(EVP_PKEY *key, EVP_PKEY *pub) {
    Bytes m{'K', 'e', 'r', 'n', 0, 1};
    Bytes sig = sign(key, m);
    require(!sig.empty() && verify(pub, m, sig), "valid signature rejected");
    m[0] ^= 1;
    require(!verify(pub, m, sig), "altered message accepted");
    m[0] ^= 1;
    sig[0] ^= 1;
    require(!verify(pub, m, sig), "altered signature accepted");
    sig[0] ^= 1;
    size_t n = sig.size();
    sig.push_back(0);
    require(!verify(pub, m, sig), "long signature accepted");
    sig.resize(n - 1);
    require(!verify(pub, m, sig), "short signature accepted");
    return n;
}

void local(const char *name) {
    Key key = generate(name);
    Bytes bytes = component(key.get(), OSSL_PKEY_PARAM_PUB_KEY);
    Key pub = import_key(name, bytes);
    require(pub && public_encoding(pub.get()), "public encoding check");
    const size_t pk = bytes.size(), sk = length(key.get(), OSSL_PKEY_PARAM_PRIV_KEY);
    bytes.push_back(0);
    require(!import_key(name, bytes), "long public key accepted");
    bytes.resize(pk - 1);
    require(!import_key(name, bytes), "short public key accepted");
    const bool kem = std::strncmp(name, "ML-KEM-", 7) == 0;
    const size_t n = kem ? local_kem(key.get(), pub.get()) : local_signature(key.get(), pub.get());
    no_entropy(name);
    std::printf("%zu %zu %zu\n", pk, sk, n);
}

void check_vector(const char *name, unsigned kind) {
    Bytes a = field(), b = field(), c = field(), d = field();
    if (kind == 1) {
        Key key = generate(name, a);
        require(component(key.get(), OSSL_PKEY_PARAM_PUB_KEY) == b &&
                component(key.get(), OSSL_PKEY_PARAM_PRIV_KEY) == c, "key generation mismatch");
    } else if (kind == 2) {
        Key pub = import_key(name, a);
        Secret secret;
        require(pub && encapsulate(pub.get(), secret, b) == c && d.size() == 32 &&
                CRYPTO_memcmp(secret.value.data(), d.data(), 32) == 0, "encapsulation mismatch");
    } else if (kind == 3) {
        Key key = import_key(name, a, true);
        Secret secret;
        require(key && decapsulate(key.get(), b, secret) && c.size() == 32 &&
                CRYPTO_memcmp(secret.value.data(), c.data(), 32) == 0, "decapsulation mismatch");
    } else if (kind == 4 || kind == 5) {
        Key key = import_key(name, a, kind == 4);
        require(bool(key) == (b == Bytes{1}), "key validation mismatch");
    } else if (kind == 6 || kind == 7) {
        Key key = import_key(name, a);
        require(key && verify(key.get(), b, c, d) == (kind == 6), "signature outcome mismatch");
    } else {
        throw std::runtime_error("unknown ACVP operation");
    }
}

void artifact(const char *name) {
    require(std::strcmp(name, "ML-DSA-65") == 0, "wrong release algorithm");
    const Bytes file = field(4194304);
    require(file.size() >= 4 && std::memcmp(file.data(), "\x7f" "ELF", 4) == 0, "need ELF input");
    const std::string policy = "Kern artifact\nVersion 1\nML-DSA-65\n";
    Bytes body(policy.begin(), policy.end());
    body.insert(body.end(), file.begin(), file.end());
    Key signing = generate(name), other = generate(name);
    Bytes public_bytes = component(signing.get(), OSSL_PKEY_PARAM_PUB_KEY);
    Key pub = import_key(name, public_bytes);
    const Bytes signature = sign(signing.get(), body);
    auto accepts = [&](EVP_PKEY *key, const Bytes &m, const Bytes &s) {
        return m.size() >= policy.size() && std::memcmp(m.data(), policy.data(), policy.size()) == 0 &&
               EVP_PKEY_is_a(key, "ML-DSA-65") == 1 && verify(key, m, s);
    };
    require(pub && accepts(pub.get(), body, signature), "artifact signature");
    require(!accepts(other.get(), body, signature), "wrong key accepted");
    body.back() ^= 1;
    require(!accepts(pub.get(), body, signature), "altered artifact accepted");
    body.back() ^= 1;
    for (auto index : {policy.find('1'), policy.find('6')}) {
        Bytes mutated = body;
        if (index == policy.find('1')) {
            mutated.at(index) = '0';
        } else {
            mutated.at(index) = '4';
            mutated.at(index + 1) = '4';
        }
        require(!accepts(pub.get(), mutated, signature), "modified policy accepted");
        Bytes fresh = sign(signing.get(), mutated);
        require(verify(pub.get(), mutated, fresh) && !accepts(pub.get(), mutated, fresh),
                "forbidden signed policy accepted");
    }
}
}  // namespace

int main(int argc, char **argv) {
    if (argc != 3) return 64;
    unsigned index = 0;
    try {
        require(std::strcmp(OpenSSL_version(OPENSSL_VERSION), "OpenSSL 4.1.1 1 Dec 2026") == 0,
                "unapproved libcrypto version");
        const std::string mode = argv[1];
        if (mode == "local") {
            local(argv[2]);
        } else if (mode == "artifact") {
            artifact(argv[2]);
        } else if (mode == "vectors") {
            const unsigned n = word();
            require(0 < n && n <= 1024, "invalid vector count");
            for (index = 1; index <= n; ++index) check_vector(argv[2], word());
            std::printf("%u\n", n);
        } else {
            return 64;
        }
        require(std::getc(stdin) == EOF && !std::ferror(stdin), "unexpected trailing input");
    } catch (const std::exception &error) {
        std::fprintf(stderr, "item %u: %s\n", index, error.what());
        return 1;
    }
}
