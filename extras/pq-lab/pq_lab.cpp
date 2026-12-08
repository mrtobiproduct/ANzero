// ANzero PQ Lab: experimental primitive benchmark, not consensus code.
#include <openssl/evp.h>
#include <openssl/crypto.h>
#include <openssl/err.h>
#include <chrono>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <vector>
#include <array>
#include <string>
#include <algorithm>
using B=std::vector<unsigned char>;
using K=std::unique_ptr<EVP_PKEY,decltype(&EVP_PKEY_free)>;
using C=std::unique_ptr<EVP_PKEY_CTX,decltype(&EVP_PKEY_CTX_free)>;
using M=std::unique_ptr<EVP_MD_CTX,decltype(&EVP_MD_CTX_free)>;
using Clock=std::chrono::steady_clock;
void check(bool ok,const char* what){if(!ok)throw std::runtime_error(what);}
C ctx(EVP_PKEY* k){C c(EVP_PKEY_CTX_new_from_pkey(nullptr,k,nullptr),EVP_PKEY_CTX_free);check(bool(c),"context");return c;}
K key(const char* a){K k(EVP_PKEY_Q_keygen(nullptr,nullptr,a),EVP_PKEY_free);check(bool(k),"keygen");return k;}
K public_key(EVP_PKEY* k,const char* a,size_t& n){check(EVP_PKEY_get_raw_public_key(k,nullptr,&n)==1,"public size");B b(n);check(EVP_PKEY_get_raw_public_key(k,b.data(),&n)==1,"public export");K p(EVP_PKEY_new_raw_public_key_ex(nullptr,a,nullptr,b.data(),n),EVP_PKEY_free);check(bool(p),"public import");return p;}
template<class F> double time_us(F f){auto t=Clock::now();f();return std::chrono::duration<double,std::micro>(Clock::now()-t).count();}
struct Secret{B b;~Secret(){if(!b.empty())OPENSSL_cleanse(b.data(),b.size());}};
void decap(EVP_PKEY* k,const B& ct,Secret& s){auto c=ctx(k);check(EVP_PKEY_decapsulate_init(c.get(),nullptr)==1,"decap init");size_t n=0;check(EVP_PKEY_decapsulate(c.get(),nullptr,&n,ct.data(),ct.size())==1,"decap size");s.b.resize(n);check(EVP_PKEY_decapsulate(c.get(),s.b.data(),&n,ct.data(),ct.size())==1,"decap");s.b.resize(n);}
B sign(EVP_PKEY* k,const B& msg){M c(EVP_MD_CTX_new(),EVP_MD_CTX_free);check(bool(c)&&EVP_DigestSignInit(c.get(),nullptr,nullptr,nullptr,k)==1,"sign init");size_t n=0;check(EVP_DigestSign(c.get(),nullptr,&n,msg.data(),msg.size())==1,"sig size");B s(n);check(EVP_DigestSign(c.get(),s.data(),&n,msg.data(),msg.size())==1,"sign");s.resize(n);return s;}
int verify(EVP_PKEY* k,const B& msg,const B& s){M c(EVP_MD_CTX_new(),EVP_MD_CTX_free);check(bool(c)&&EVP_DigestVerifyInit(c.get(),nullptr,nullptr,nullptr,k)==1,"verify init");return EVP_DigestVerify(c.get(),s.data(),s.size(),msg.data(),msg.size());}
void bench(const char* a,bool kem,int count){std::array<double,3> t{};size_t pk=0,payload=0;B msg(32,0x42);for(int i=0;i<=count;++i){K k(nullptr,EVP_PKEY_free);double g=time_us([&]{k=key(a);});auto p=public_key(k.get(),a,pk);double x,y;if(kem){B ct;Secret s,d,bad,wrong;auto c=ctx(p.get());check(EVP_PKEY_encapsulate_init(c.get(),nullptr)==1,"encap init");size_t n=0,m=0;check(EVP_PKEY_encapsulate(c.get(),nullptr,&n,nullptr,&m)==1,"encap size");ct.resize(n);s.b.resize(m);x=time_us([&]{check(EVP_PKEY_encapsulate(c.get(),ct.data(),&n,s.b.data(),&m)==1,"encap");});ct.resize(n);s.b.resize(m);y=time_us([&]{decap(k.get(),ct,d);});check(s.b==d.b&&s.b.size()==32,"secret mismatch");payload=ct.size();ct[0]^=1;decap(k.get(),ct,bad);check(bad.b!=s.b,"tampered ciphertext secret matched");ct[0]^=1;auto other=key(a);decap(other.get(),ct,wrong);check(wrong.b!=s.b,"wrong key secret matched");}else{B s;x=time_us([&]{s=sign(k.get(),msg);});y=time_us([&]{check(verify(p.get(),msg,s)==1,"valid signature rejected");});payload=s.size();s[0]^=1;check(verify(p.get(),msg,s)==0,"tampered signature not rejected cleanly");s[0]^=1;msg[0]^=1;check(verify(p.get(),msg,s)==0,"tampered message not rejected cleanly");msg[0]^=1;auto other=key(a);check(verify(other.get(),msg,s)==0,"wrong key not rejected cleanly");}if(i){t[0]+=g;t[1]+=x;t[2]+=y;}}std::cout<<a<<','<<count<<','<<pk<<','<<payload<<','<<t[0]/count<<','<<t[1]/count<<','<<t[2]/count<<",PASS\n";}
int main(int argc,char** argv){try{int n=argc>=2?std::stoi(argv[1]):100;int slow=argc==3?std::stoi(argv[2]):3;check(argc<=3&&n>=1&&n<=10000&&slow>=1&&slow<=100,"iterations: fast 1..10000, slow 1..100");std::cerr<<OpenSSL_version(OPENSSL_VERSION)<<'\n';std::cout<<"algorithm,iterations,public_key_bytes,ciphertext_or_signature_bytes,keygen_us,encap_or_sign_us,decap_or_verify_us,status\n";bench("ML-KEM-768",true,n);bench("ML-KEM-1024",true,n);bench("ML-DSA-65",false,n);bench("ML-DSA-87",false,n);bench("SLH-DSA-SHAKE-256s",false,slow);return 0;}catch(const std::exception& e){std::cerr<<"FAIL: "<<e.what()<<'\n';ERR_print_errors_fp(stderr);return 1;}}
