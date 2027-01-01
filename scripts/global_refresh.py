#!/usr/bin/env python3
"""Aggregate Hong Kong nodes from public subscriptions into hk.yaml (strict).

Strict pipeline (Wei, 2026-12-28): fetch HK-named nodes from public
subscriptions, dedupe, TCP liveness test, ipfinal purity score >= 60
and geo country = HK. Publish however many pass (no padding to 120).
If zero pass, exit non-zero WITHOUT touching hk.yaml.
"""
import collections
import concurrent.futures
import datetime
import hashlib
import json
import os
import re
import socket
import sys
import time
import urllib.request

import requests
import yaml
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_SLICE=os.environ.get("GLOBAL_SLICE","")
TARGET_MAX = 120
MIN_SCORE = 90
OUTPUT = sys.argv[1] if len(sys.argv) > 1 else "hk.yaml"
UDP_TYPES = {"hysteria2", "hysteria", "tuic"}

SOURCES = [
    ("cheshi888-residential", "https://raw.githubusercontent.com/cheshi888/freesub-v2/main/output/residential-clash.yaml"),
    ("hezhanleiok-residential", "https://raw.githubusercontent.com/hezhanleiok/freesub/main/output/residential-clash.yaml"),
    ("meroseem-residential", "https://raw.githubusercontent.com/meroseem/acaesub/main/output/residential-clash.yaml"),
    ("cheshi888-all", "https://raw.githubusercontent.com/cheshi888/freesub-v2/main/output/clash.yaml"),
    ("Au1rxx-all", "https://raw.githubusercontent.com/Au1rxx/free-vpn-subscriptions/main/output/clash.yaml"),
    ("Butterfiy-all", "https://raw.githubusercontent.com/Butterfiy810906/freeip/main/output/clash.yaml"),
    ("such757-all", "https://raw.githubusercontent.com/such757/freeip/main/output/clash.yaml"),
    ("ripaojiedian", "https://raw.githubusercontent.com/ripaojiedian/freenode/main/clash"),
    ("peasoft", "https://raw.githubusercontent.com/peasoft/NoMoreWalls/master/list.meta.yml"),
    ("Ruk1ng001", "https://raw.githubusercontent.com/Ruk1ng001/freeSub/main/clash.yaml"),
    ("zhuhaiuk", "https://raw.githubusercontent.com/zhuhaiuk/free-nodes/main/clash_config.yaml"),
    ("passionsu-su", "https://raw.githubusercontent.com/passionsu-su/free-nodes/main/clashmi/clashmi.yaml"),
    ("ssrsub", "https://raw.githubusercontent.com/ssrsub/ssr/master/clash.yaml"),
    ("lemonnova-asia", "https://raw.githubusercontent.com/lemonnova/free-clash-nodes/main/sub/asia.yaml"),
    ("lemonnova", "https://raw.githubusercontent.com/lemonnova/free-clash-nodes/main/clash.yaml"),
    ("ermaozi", "https://raw.githubusercontent.com/ermaozi/get_subscribe/main/subscribe/clash.yml"),
    ("anaer", "https://raw.githubusercontent.com/anaer/Sub/main/clash.yaml"),
    ("vxiaov", "https://raw.githubusercontent.com/vxiaov/free_proxies/main/clash/clash.provider.yaml"),
    ("free18", "https://raw.githubusercontent.com/free18/v2ray/main/c.yaml"),
    ("mahdibland", "https://raw.githubusercontent.com/mahdibland/V2RayAggregator/master/Eternity.yml"),
    ("Au1rxx-HK", "https://raw.githubusercontent.com/Au1rxx/free-vpn-subscriptions/main/output/by-country/clash-HK.yaml"),
    ("Butterfiy-HK", "https://raw.githubusercontent.com/Butterfiy810906/freeip/main/output/by-country/clash-HK.yaml"),
    ("cheshi888-HK", "https://raw.githubusercontent.com/cheshi888/freesub-v2/main/output/by-country/clash-HK.yaml"),
    ("looomix", "https://raw.githubusercontent.com/looomix/Node-Configs/refs/heads/main/configs/clash/config.yaml"),
    ("hongkongclash", "https://hongkongclash.github.io/uploads/2026/12/0-20261223.yaml"),
    ("heleihub", "https://raw.githubusercontent.com/heleihub/Free-node-subscription/main/output/clash.yaml"),
    ("clashnodefree", "https://clashnodefree.com/sub/clash.yml"),
    ("735754647", "https://735754647.github.io/Free-Nodes/clash.yaml"),
    ("xrayvip", "https://www.xrayvip.com/free.yaml"),
    ("sunmiao4458", "https://sunmiao4458.github.io/free-proxy-airport/clash.yaml"),
    ("SnapdragonLee", "https://raw.githubusercontent.com/SnapdragonLee/SystemProxy/master/dist/clash_config.yaml"),
    ("dalazhi", "https://raw.githubusercontent.com/dalazhi/v2ray/main/dalazhi.yaml"),
    ("shaoyouvip", "https://raw.githubusercontent.com/shaoyouvip/free/refs/heads/main/all.yaml"),
    ("HDYOU", "https://raw.githubusercontent.com/HDYOU/porxy/main/rules/github-clash-all.yaml"),
    ("nostalume", "https://raw.githubusercontent.com/nostalume/FreeNodes/HEAD/nodes/merged.yaml"),
    ("LalatinaHub", "https://raw.githubusercontent.com/LalatinaHub/LatinaSub/main/result/clash.yaml"),
    ("shifeiquan520", "https://raw.githubusercontent.com/shifeiquan520/shifeiquan3/main/output/clash.yaml"),
    ("snakem982", "https://raw.githubusercontent.com/snakem982/proxypool/main/source/clash-meta-2.yaml"),
    ("looomix-fast", "https://raw.githubusercontent.com/looomix/Node-Configs/refs/heads/main/configs/clash/fast.yaml"),
    ("nodesradar", "https://radarhub.top/clash.yaml"),
    ("such757-HK", "https://raw.githubusercontent.com/such757/freeip/main/output/by-country/clash-HK.yaml"),
    ("dongchengjie", "https://raw.githubusercontent.com/dongchengjie/airport/refs/heads/main/subs/merged/tested_within.yaml"),
    ("chenbaomei0532", "https://raw.githubusercontent.com/chenbaomei0532/freesub/main/output/clash.yaml"),
    ("yy1588133", "https://raw.githubusercontent.com/yy1588133/proxy-pool/main/clash.yaml"),
    ("zhulinghuanyu", "https://raw.githubusercontent.com/zhulinghuanyu/Subscribe/main/clash.yaml"),
    ("vpn-sub-links", "https://raw.githubusercontent.com/VPN-Subcription-Links/ClashX-V2Ray-TopFreeProxy/main/combine/clash.config.yaml"),
    ("ermaozi", "https://raw.githubusercontent.com/ermaozi/get_subscribe/main/subscribe/clash.yml"),
    ("mahdibland", "https://raw.githubusercontent.com/mahdibland/ShadowsocksAggregator/master/Eternity.yml"),
    ("0xRadikal-verified", "https://raw.githubusercontent.com/0xRadikal/Free-v2ray-Configs/main/verified/clash.yaml"),
    ("0xRadikal-fast", "https://raw.githubusercontent.com/0xRadikal/Free-v2ray-Configs/main/fast/clash.yaml"),
    ("0xRadikal-secure", "https://raw.githubusercontent.com/0xRadikal/Free-v2ray-Configs/main/secure/clash.yaml"),
    ("awesome-vpn", "https://raw.githubusercontent.com/awesome-vpn/awesome-vpn/master/clash.yaml"),
    ("F0rc3Run", "https://raw.githubusercontent.com/F0rc3Run/F0rc3Run/refs/heads/main/Best-Results/clash.yaml"),
    ("thordata", "https://thordata.github.io/awesome-free-proxy-list/data/clash/all.yaml"),
    ("anaer-curated", "https://anaer.github.io/Sub/proxies.yaml"),
    ("looomix-light", "https://raw.githubusercontent.com/looomix/Node-Configs/refs/heads/main/configs/clash/light.yaml"),
    ("looomix-proxies", "https://raw.githubusercontent.com/looomix/Node-Configs/refs/heads/main/configs/clash/proxies.yaml"),
    ("cheshi888-residential-HK", "https://raw.githubusercontent.com/cheshi888/freesub-v2/main/output/residential-by-country/clash-HK.yaml"),
    ("cheshi888-residential-JP", "https://raw.githubusercontent.com/cheshi888/freesub-v2/main/output/residential-by-country/clash-JP.yaml"),
    ("cheshi888-residential-SG", "https://raw.githubusercontent.com/cheshi888/freesub-v2/main/output/residential-by-country/clash-SG.yaml"),
    ("cheshi888-residential-US", "https://raw.githubusercontent.com/cheshi888/freesub-v2/main/output/residential-by-country/clash-US.yaml"),
    ("cheshi888-residential-TW", "https://raw.githubusercontent.com/cheshi888/freesub-v2/main/output/residential-by-country/clash-TW.yaml"),
    ("Pawdroid", "https://raw.githubusercontent.com/Pawdroid/Free-servers/main/sub"),
    ("lucas8864", "https://raw.githubusercontent.com/lucas8864/freesub/main/output/clash.yaml"),
    ("lucas8864-residential-TW", "https://raw.githubusercontent.com/lucas8864/freesub/main/output/residential-by-country/clash-TW.yaml"),
    ("fuyujie57", "https://raw.githubusercontent.com/fuyujie57/freesub/main/output/clash.yaml"),
    ("LeilaoMi-verified", "https://raw.githubusercontent.com/LeilaoMi/AutoMergePublicNodes-Optimized/main/output/verified.yaml"),
    ("LeilaoMi-global", "https://raw.githubusercontent.com/LeilaoMi/AutoMergePublicNodes-Optimized/main/output/global.yaml"),
    ("ProxyRift-light", "https://raw.githubusercontent.com/rekt0ro/ProxyRift/main/subscriptions/light-clash.yaml"),
    ("ProxyRift-all", "https://raw.githubusercontent.com/rekt0ro/ProxyRift/main/subscriptions/all-clash.yaml"),
    ("CNT-Cafe", "https://raw.githubusercontent.com/CNT-Cafe/Public-Configs/main/%E2%9C%A7%20Public%20Configs"),
    ("ALIILAPRO", "https://raw.githubusercontent.com/ALIILAPRO/v2rayNG-Config/main/sub.txt"),
    ("OpenRay", "https://raw.githubusercontent.com/sakha1370/OpenRay/refs/heads/main/output/v2rayn.txt"),
    ("Alirewa-sub1", "https://raw.githubusercontent.com/Alirewa/V2ray-Configs/main/sub1.txt"),
    ("chengaopan", "https://raw.githubusercontent.com/chengaopan/AutoMergePublicNodes/master/list.meta.yml"),
    ("barry-far", "https://raw.githubusercontent.com/barry-far/V2ray-config/main/Sub1.txt"),
    ("TheSpeedX-http", "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt"),
    ("monosans-http", "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt"),
    ("jetkai-http", "https://raw.githubusercontent.com/jetkai/proxy-list/main/online-proxies/txt/proxies-http.txt"),
    ("clarketm-http", "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt"),
    ("vakhov-http", "https://raw.githubusercontent.com/vakhov/fresh-proxy-list/master/http.txt"),
    ("proxifly-http", "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/http/data.txt"),
    ("yitong2333", "https://raw.githubusercontent.com/yitong2333/proxy-minging/refs/heads/main/v2ray.txt"),
    ("jetkai-https", "https://raw.githubusercontent.com/jetkai/proxy-list/main/online-proxies/txt/proxies-https.txt"),
    ("ALIILAPRO-http", "https://raw.githubusercontent.com/ALIILAPRO/Proxy/main/http.txt"),
    ("roosterkid-https", "https://raw.githubusercontent.com/roosterkid/openproxylist/main/HTTPS_RAW.txt"),
    ("MustafaBaqer", "https://raw.githubusercontent.com/MustafaBaqer/VestraNet-Nodes/main/subscriptions/mix-base64.txt"),
    ("haiwanai", "https://raw.githubusercontent.com/haiwanai/free-nodes/main/sub.yaml"),
    ("nodepulse-fast", "https://raw.githubusercontent.com/badhope/nodepulse/main/site/clash-fast.yaml"),
    ("nodepulse-asia", "https://raw.githubusercontent.com/badhope/nodepulse/main/site/clash-asia.yaml"),
    ("nodepulse-ai", "https://raw.githubusercontent.com/badhope/nodepulse/main/site/clash-ai.yaml"),
    ("FreeHarbor", "https://raw.githubusercontent.com/Leechuihui/FreeHarbor/main/clients/clash.yaml"),
    ("qiulinw6-residential", "https://raw.githubusercontent.com/qiulinw6-cpu/freesub-residential/main/clash.yaml"),
    ("jiedianshouce", "https://jiedianshouce.com/free-nodes/latest.yaml"),
]

HK_RE = re.compile(r"香港|hong\s*kong|🇭🇰|\bHK\b|\bHKG\b|-HK|_HK|HK-|HK_", re.I)


import base64 as _b64
def parse_links(data):
    text=data.strip()
    if "://" not in text:
        try: text=_b64.b64decode(text+"="*(-len(text)%4)).decode("utf-8","ignore")
        except Exception: return []
    out=[]
    for line in text.splitlines():
        m=re.fullmatch(r"(?:https?://)?(\d{1,3}(?:\.\d{1,3}){3}):(\d{2,5})",line.strip())
        if m:
            out.append({"name":"http-proxy","type":"http","server":m.group(1),"port":int(m.group(2))}); continue
        line=line.strip()
        try:
            if line.startswith("vmess://"):
                j=json.loads(_b64.b64decode(line[8:]+"="*(-len(line[8:])%4)))
                out.append({"name":j.get("ps","vmess"),"type":"vmess","server":j.get("add"),"port":int(j.get("port",443)),"uuid":j.get("id"),"alterId":int(j.get("aid",0)),"cipher":j.get("scy","auto"),"tls":j.get("tls")=="tls","servername":j.get("sni") or j.get("host"),"network":j.get("net","tcp"),"ws-opts":{"path":j.get("path","/"),"headers":{"Host":j.get("host","")}} if j.get("net")=="ws" else None})
            elif "://" in line:
                u=urllib.parse.urlparse(line); scheme=u.scheme.lower()
                if scheme not in ("vless","trojan","ss","hysteria2","hy2","tuic"): continue
                q=dict(urllib.parse.parse_qsl(u.query))
                typ={"hy2":"hysteria2"}.get(scheme,scheme)
                pr={"name":urllib.parse.unquote(u.fragment or typ),"type":typ,"server":u.hostname,"port":u.port or 443}
                if typ=="vless": pr.update(uuid=urllib.parse.unquote(u.username or ""),tls=q.get("security") in ("tls","reality"),servername=q.get("sni"),network=q.get("type","tcp"),flow=q.get("flow"))
                elif typ in ("trojan","hysteria2"): pr.update(password=urllib.parse.unquote(u.username or ""),sni=q.get("sni"))
                elif typ=="tuic": pr.update(uuid=urllib.parse.unquote(u.username or ""),password=urllib.parse.unquote(u.password or ""),sni=q.get("sni"))
                elif typ=="ss":
                    cred=urllib.parse.unquote(u.username or "")
                    if u.password: pr.update(cipher=cred,password=urllib.parse.unquote(u.password))
                    else:
                        dec=_b64.urlsafe_b64decode(cred+"="*(-len(cred)%4)).decode(); pr["cipher"],pr["password"]=dec.split(":",1)
                if q.get("security")=="reality": pr["reality-opts"]={"public-key":q.get("pbk"),"short-id":q.get("sid")}
                if q.get("type")=="ws": pr["ws-opts"]={"path":q.get("path","/"),"headers":{"Host":q.get("host","")}}
                if q.get("type")=="grpc": pr["grpc-opts"]={"grpc-service-name":q.get("serviceName","")}
                out.append({k:v for k,v in pr.items() if v not in (None,"")})
        except Exception: continue
    return out


def fetch_hk():
    allp = {}
    for name, url in SOURCES:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "ignore")
            doc = yaml.safe_load(data)
            proxies = (doc or {}).get("proxies") or [] if isinstance(doc, dict) else []
            if not proxies:
                proxies = parse_links(data)
            hk = [p for p in proxies if isinstance(p, dict)]
            new = 0
            for p in hk:
                if not (p.get("server") and p.get("port") and p.get("type")):
                    continue
                if str(p.get("type")).lower() not in ("ss","vmess","vless","trojan","hysteria2","hysteria","tuic","http","socks5","anytls","snell","mieru","shadowtls","wireguard"):
                    continue
                try: p["port"]=int(p["port"])
                except Exception: continue
                if p.get("uuid") and not re.fullmatch(r"[0-9a-fA-F-]{36}", str(p["uuid"])): continue
                if str(p.get("type")).lower()=="ss" and str(p.get("cipher","")).lower() not in ("aes-128-gcm","aes-256-gcm","chacha20-ietf-poly1305","2022-blake3-aes-128-gcm","2022-blake3-aes-256-gcm","2022-blake3-chacha20-poly1305","aes-128-cfb","aes-256-cfb","chacha20-ietf","xchacha20-ietf-poly1305","rc4-md5","none"): continue
                key = (str(p.get("server", "")).lower(),
                       str(p.get("port", "")),
                       str(p.get("type", "")).lower(),
                       hashlib.md5(str(p.get("uuid") or p.get("password") or "").encode()).hexdigest()[:8])
                if key in allp:
                    allp[key]["seen"] += 1
                else:
                    allp[key] = {"src": name, "proxy": p, "seen": 1}
                    new += 1
            print(f"{name}: total={len(proxies)} hk={len(hk)} new_endpoint={new}")
        except Exception as e:
            print(f"{name}: FAIL {type(e).__name__} {e}")
    print("TOTAL unique hk endpoints:", len(allp))
    return list(allp.values())


def resolve(server):
    try:
        return socket.gethostbyname(server)
    except Exception:
        return None


def tcp_test(item):
    p = item["proxy"]
    ip = resolve(str(p["server"]))
    item["ip"] = ip
    if not ip:
        item["alive"] = False
        return item
    if str(p.get("type", "")).lower() in UDP_TYPES:
        item["alive"] = True
        item["latency_ms"] = None  # UDP: no TCP test
        return item
    t0 = time.time()
    try:
        with socket.create_connection((ip, int(p["port"])), timeout=4):
            item["alive"] = True
            item["latency_ms"] = int((time.time() - t0) * 1000)
    except Exception:
        item["alive"] = False
        item["latency_ms"] = None
    return item


# --- ipfinal purity (script originally provided by Wei, 2026-12-23) ---
IPF_BASE = "https://api.ipfinal.com/api"
IPF_UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")


def _solve_pow(challenge, difficulty):
    d = int(difficulty)
    n = 0
    while True:
        h = hashlib.sha256(f"{challenge}:{n}".encode()).digest()
        full, rem = d // 8, d % 8
        if all(h[i] == 0 for i in range(full)) and (not rem or h[full] >> (8 - rem) == 0):
            return str(n)
        n += 1


def ipfinal_report(ip):
    s = requests.Session()
    s.headers.update({"User-Agent": IPF_UA, "Origin": "https://ipfinal.com",
                      "Referer": "https://ipfinal.com/",
                      "Accept": "application/json", "x-client": "ip-risk-client"})
    sess = os.urandom(12).hex()
    s.headers["ip-session"] = sess
    r = s.get(f"{IPF_BASE}/pow", timeout=20)
    if r.status_code != 200:
        return None
    d = r.json().get("data", {})
    ch, diff = d.get("challenge"), d.get("difficulty", 0)
    nonce = _solve_pow(ch, diff)
    h = {"x-pow-challenge": ch, "x-pow-nonce": nonce, "ip-session": sess}
    for _ in range(3):
        r = s.get(f"{IPF_BASE}/report/{ip}", headers=h, timeout=40)
        if r.status_code == 428:
            try:
                p = r.json().get("pow", {})
                ch, diff = p.get("challenge", ch), p.get("difficulty", diff)
                h["x-pow-challenge"] = ch
                h["x-pow-nonce"] = _solve_pow(ch, diff)
                continue
            except Exception:
                pass
        break
    if r.status_code != 200:
        return None
    body = r.content
    if r.headers.get("content-type", "").startswith("application/x-ipf-enc"):
        key = hashlib.sha256(f"aes:{ch}".encode()).digest()
        body = AESGCM(key).decrypt(body[:12], body[12:], None)
    return json.loads(body).get("data")


_PURITY_CACHE={}
try:
    _PURITY_CACHE={k:v for k,v in json.load(open(f"purity_cache{_SLICE}.json",encoding="utf-8")).items() if v and v.get("score") is not None}
    print(f"purity cache loaded {len(_PURITY_CACHE)}")
except Exception: pass
def purity_for_ip(ip):
    if ip in _PURITY_CACHE: return ip,_PURITY_CACHE[ip]
    try:
        d = ipfinal_report(ip)
        if not d:
            time.sleep(1)
            d = ipfinal_report(ip)
        if not d:
            return ip, None
        info={
            "score": (d.get("score") or {}).get("total"),
            "country": (d.get("geo") or {}).get("countryCode"),
            "ip_type": d.get("ipType"),
            "org": (d.get("network") or {}).get("asOrg"),
        }
        _PURITY_CACHE[ip]=info
        return ip, info
    except Exception as e:
        print(f"ipfinal {ip}: FAIL {type(e).__name__}")
        return ip, None


# --- mihomo real proxy test: delay test + exit IP via controller API ---
import subprocess
import tempfile
import urllib.parse


def _mihomo_shard(args):
    """One mihomo instance: delay-test its shard, then serial exit-IP
    within the shard. Shards run in parallel (Wei 2026-12-31 deep dig)."""
    shard_idx, items, binary = args
    mixed = 17890 + shard_idx * 2
    ctrl = 19090 + shard_idx * 2
    proxies, name_map = [], {}
    for n, i in enumerate(items):
        q = dict(i["proxy"]); q["name"] = f"node{n}"
        proxies.append(q); name_map[q["name"]] = i
    cfg = {"mixed-port": mixed, "allow-lan": False, "mode": "global",
           "log-level": "error", "ipv6": False,
           "external-controller": f"127.0.0.1:{ctrl}",
           "proxies": proxies,
           "proxy-groups": [{"name": "GLOBAL", "type": "select",
                             "proxies": [q["name"] for q in proxies]}],
           "rules": ["MATCH,GLOBAL"]}
    tmp = tempfile.mkdtemp(); cfg_path = os.path.join(tmp, "config.yaml")
    with open(cfg_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False, width=1000)
    proc = subprocess.Popen([binary, "-d", tmp, "-f", cfg_path],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    api = f"http://127.0.0.1:{ctrl}"
    try:
        started=False
        for _ in range(50):
            if proc.poll() is not None: break
            try:
                requests.get(api + "/version", timeout=2); started=True; break
            except Exception:
                time.sleep(0.2)
        if not started:
            proc.terminate()
            if len(items)>1:
                mid=len(items)//2
                print(f"shard{shard_idx}: mihomo start fail, bisect {len(items)}",flush=True)
                return _mihomo_shard((shard_idx,items[:mid],binary))+_mihomo_shard((shard_idx,items[mid:],binary))
            return []
        def delay(name):
            try:
                r = requests.get(f"{api}/proxies/{name}/delay",
                    params={"url": "http://www.gstatic.com/generate_204",
                            "timeout": 6000}, timeout=10)
                if r.status_code == 200:
                    return name, r.json().get("delay")
            except Exception:
                pass
            return name, None
        passed = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=30) as ex:
            for name, d in ex.map(delay, list(name_map)):
                if d is not None:
                    item = name_map[name]; item["delay_ms"] = d
                    item["_mname"] = name; passed.append(item)
        real = []
        for item in passed:
            try:
                requests.put(f"{api}/proxies/GLOBAL",
                             json={"name": item["_mname"]}, timeout=5)
                r = requests.get("https://api.ipify.org?format=json", timeout=12,
                    proxies={"http": f"socks5h://127.0.0.1:{mixed}",
                             "https": f"socks5h://127.0.0.1:{mixed}"})
                exit_ip = r.json().get("ip")
                if exit_ip:
                    item["exit_ip"] = exit_ip; real.append(item)
            except Exception:
                continue
        print(f"shard{shard_idx}: delay {len(passed)}/{len(items)} exit {len(real)}", flush=True)
        return real
    finally:
        proc.terminate()
        try: proc.wait(timeout=5)
        except Exception: proc.kill()


def mihomo_test(items):
    binary = os.environ.get("MIHOMO_BIN", "./mihomo")
    if not os.path.exists(binary):
        print("mihomo binary not found, TCP-only fallback")
        for i in items:
            i["delay_ms"] = i.get("latency_ms"); i["exit_ip"] = i.get("ip")
        return items
    shards_n = 16
    shards = [items[k::shards_n] for k in range(shards_n)]
    shards = [sh for sh in shards if sh]
    real = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(shards)) as ex:
        for part in ex.map(_mihomo_shard,
                           [(k, sh, binary) for k, sh in enumerate(shards)]):
            real.extend(part)
    for i in real:
        i.pop("_mname", None)
    print(f"MIHOMO parallel exit-ip ok {len(real)}/{len(items)} shards={len(shards)}")
    return real

POOL_FILE = f"global_pool{_SLICE}.json"
CUMULATIVE_FILE = f"global_cumulative{_SLICE}.json"  # Wei 2027-01-02: cumulative baseline, protected until device-tested/removed
RETAINED_FILE = f"global_retained{_SLICE}.json"  # Wei 2026-12-30: keep prev premium/backup one extra round
RETAINED_MAX = 20
BACKUP_MIN_SCORE = 80
BACKUP_MAX = 60
LIFELINE_MAX = 15  # Wei 2026-12-29: lifeline group, alive+HK exit first, purity labelled


def load_pool():
    try:
        return json.load(open(POOL_FILE, encoding="utf-8"))
    except Exception:
        return []


def _endpoint_key(pr):
    return (str(pr.get("server", "")).lower(), str(pr.get("port", "")),
            str(pr.get("type", "")).lower())


def load_retained_state():
    """State: {"prev": [...], "force": [...], "longterm": [...]}; entry={proxy,src,score}.
    longterm = Wei phone-verified alive, kept every round until Wei removes.
    Fallback: derive prev premium/backup from existing OUTPUT hk.yaml."""
    try:
        st = json.load(open(RETAINED_FILE, encoding="utf-8"))
        if isinstance(st, dict):
            return st.get("prev") or [], st.get("force") or [], st.get("longterm") or []
    except Exception:
        pass
    prev = []
    try:
        doc = yaml.safe_load(open(OUTPUT, encoding="utf-8")) or {}
        for pr in doc.get("proxies") or []:
            name = str(pr.get("name", ""))
            if ("全球精选" in name or "全球备用" in name) and "保留待测" not in name:
                parts = [x.strip() for x in name.split("|")]
                score = None
                m = re.search(r"纯净(\d+)", name)
                if m:
                    score = int(m.group(1))
                prev.append({"proxy": pr, "src": parts[1] if len(parts) > 1 else "prev",
                             "score": score})
    except Exception:
        pass
    return prev, [], []


def load_cumulative_entries():
    """Cumulative baseline entries {proxy,src,score,tier,last_pass}.

    Wei 2027-01-02 root fix: the premium set accumulated over many mining
    rounds is a baseline, not one refresh output. It lives in
    global_cumulative.json apart from the published file, is fed back into
    every refresh for retesting, and is never dropped by a single run:
    entries that pass re-enter premium/backup on the unchanged lines,
    entries that do not pass stay published in a clearly labelled
    cumulative-retained group (never auto-select, never relabelled as
    premium) and stay in the baseline for the next round, until Wei
    device-tests the set or orders removals. Fallback when the state file
    is absent: derive the baseline from the current published premium/
    backup so the first run after this change is already protected."""
    try:
        st = json.load(open(CUMULATIVE_FILE, encoding="utf-8"))
        entries = st.get("entries") if isinstance(st, dict) else st
        out = [e for e in (entries or [])
               if isinstance(e, dict) and (e.get("proxy") or {}).get("server")]
        if out:
            return out
    except Exception:
        pass
    out = []
    try:
        doc = yaml.safe_load(open(OUTPUT, encoding="utf-8")) or {}
        for pr in doc.get("proxies") or []:
            name = str(pr.get("name", ""))
            if "保留" in name:
                continue
            tier = ("premium" if "全球精选" in name
                    else "backup" if "全球备用" in name else None)
            if not tier:
                continue
            parts = [x.strip() for x in name.split("|")]
            m = re.search(r"(?:纯净|原分)(\d+)", name)
            out.append({"proxy": pr,
                        "src": parts[1] if len(parts) > 1 else "prev",
                        "score": int(m.group(1)) if m else None,
                        "tier": tier})
    except Exception:
        pass
    return out


def merge_cumulative(old_entries, premium, backup, today):
    """Merge this round's passers into the baseline. Existing entries are
    kept (score/tier refreshed when they pass again); new premium/backup
    passers are added. Nothing is removed here: removal waits for Wei's
    device test or explicit order, so a single weak round cannot shrink
    the accumulated set."""
    merged = {}
    for e in old_entries:
        pr = e.get("proxy") or {}
        if pr.get("server"):
            merged[_endpoint_key(pr)] = dict(e)
    for tier, group in (("premium", premium), ("backup", backup)):
        for i in group:
            k = _endpoint_key(i["proxy"])
            old = merged.get(k, {})
            # Tier is monotonic in the baseline: one round's purity dip
            # (e.g. 97 -> 86 on the same exit) must not erode the
            # accumulated premium set before Wei device-tests it. The
            # published name still shows the original score as 原分 and
            # the not-requalified label when it misses a round; only
            # Wei's test or explicit removal demotes/removes it.
            keep_tier = ("premium" if "premium" in (old.get("tier"), tier)
                         else "backup")
            merged[k] = {"proxy": i["proxy"], "src": i["src"],
                         "score": max(old.get("score") or 0, i["score"]),
                         "tier": keep_tier,
                         "first_seen": old.get("first_seen", today),
                         "last_pass": today}
    return sorted(merged.values(),
                  key=lambda e: (-(e.get("score") or 0), str(e.get("src"))))


def compute_cumulative_retained(cumulative_entries, current_groups):
    """Baseline entries that did not re-qualify this round. They stay
    published, labelled as cumulative-retained with their original score,
    instead of vanishing or being passed off as premium."""
    passed = {_endpoint_key(i["proxy"]) for g in current_groups for i in g}
    out, seen = [], set()
    for e in cumulative_entries:
        pr = e.get("proxy") or {}
        k = _endpoint_key(pr)
        if not pr.get("server") or k in seen or k in passed:
            continue
        out.append(e)
        seen.add(k)
    return out


def compute_retained(prev, force, current_groups, longterm=()):
    """Return (retained_entries, passed_keys).
    force entries are always retained once (rescue seed) and removed from
    current groups by caller; prev entries retained only if dropped out of
    every current group. Already-retained nodes are never retained again."""
    passed_keys = {_endpoint_key(i["proxy"]) for g in current_groups for i in g}
    retained, seen = [], set()
    for e in longterm:  # phone-verified: always kept, flagged longterm
        pr = e.get("proxy") or {}
        k = _endpoint_key(pr)
        if pr.get("server") and k not in seen:
            retained.append({**e, "longterm": True}); seen.add(k)
    for e in force:
        pr = e.get("proxy") or {}
        k = _endpoint_key(pr)
        if pr.get("server") and k not in seen:
            retained.append(e); seen.add(k)
    for e in prev:
        pr = e.get("proxy") or {}
        k = _endpoint_key(pr)
        if not pr.get("server") or k in seen or k in passed_keys:
            continue
        if "保留待测" in str(pr.get("name", "")):
            continue
        retained.append(e); seen.add(k)
    return retained[:RETAINED_MAX], passed_keys


def main():
    items = fetch_hk()
    pool = load_pool()
    today = datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=8))).strftime("%Y-%m-%d")
    known = {(str(i["proxy"].get("server", "")).lower(),
              str(i["proxy"].get("port", "")),
              str(i["proxy"].get("type", "")).lower()) for i in items}
    # Cumulative baseline first: feed every accumulated premium/backup
    # endpoint back in for retesting. Matched by endpoint+protocol; when a
    # source still carries the endpoint its (possibly rotated) credentials
    # are the ones retested, otherwise the baseline copy is.
    cumulative_entries = load_cumulative_entries()
    by_key = {_endpoint_key(i["proxy"]): i for i in items}
    cum_added = 0
    for e in cumulative_entries:
        pr = e.get("proxy") or {}
        k = _endpoint_key(pr)
        if k in by_key:
            by_key[k]["cumulative"] = e
        elif pr.get("server"):
            item = {"src": e.get("src", "cumulative"), "proxy": pr,
                    "seen": 1, "cumulative": e}
            items.append(item)
            by_key[k] = item
            known.add(k)
            cum_added += 1
    print(f"cumulative baseline {len(cumulative_entries)}, "
          f"refed {cum_added}, already in sources "
          f"{len(cumulative_entries) - cum_added}")
    pool_added = 0
    for e in pool:
        pr = e.get("proxy") or {}
        key = (str(pr.get("server", "")).lower(), str(pr.get("port", "")),
               str(pr.get("type", "")).lower())
        if key not in known and pr.get("server"):
            items.append({"src": e.get("src", "pool"), "proxy": pr,
                          "seen": e.get("seen", 1), "pool": e})
            known.add(key)
            pool_added += 1
    print(f"pool history {len(pool)}, retest added {pool_added}")

    with concurrent.futures.ThreadPoolExecutor(max_workers=50) as ex:
        items = list(ex.map(tcp_test, items))
    alive = [i for i in items if i.get("alive") and i.get("ip")]
    _sm=re.fullmatch(r"(\d+)/(\d+)",os.environ.get("GLOBAL_SLICE_MOD",""))
    if _sm:
        _si,_sn=int(_sm.group(1)),int(_sm.group(2))
        alive=[i for i in alive if i.get("cumulative") or int(hashlib.md5(i["ip"].encode()).hexdigest(),16)%_sn==_si]
        print(f"slice {_si}/{_sn} alive {len(alive)}")
    print(f"ALIVE {len(alive)}/{len(items)}",
          collections.Counter(i["src"] for i in alive))

    # Purity-first ordering (deep dig): score server IPs, test highest first.
    # Selection still requires real-connect + exit IP + exit purity>=90.
    _ips=sorted({i["ip"] for i in alive})
    # ip-api hosting prefilter to spend ipfinal quota on isp/residential IPs
    _host={}
    try:
        for _b in range(0,len(_ips),100):
            _batch=_ips[_b:_b+100]
            _req=urllib.request.Request("http://ip-api.com/batch?fields=query,status,hosting,proxy,mobile,isp,countryCode",
                data=json.dumps(_batch).encode(),headers={"Content-Type":"application/json","User-Agent":"Mozilla/5.0"})
            _res=json.loads(urllib.request.urlopen(_req,timeout=30).read())
            for _r in _res:
                if _r.get("status")=="success": _host[_r["query"]]=_r
            time.sleep(4.2)
        print(f"ip-api hosting info {len(_host)}/{len(_ips)} non-hosting {sum(1 for v in _host.values() if not v.get('hosting'))}",flush=True)
    except Exception as e:
        print(f"ip-api prefilter fail {type(e).__name__} {e}",flush=True)
    _ips_sorted=sorted(_ips,key=lambda ip:(0 if (_host.get(ip) and not _host[ip].get("hosting")) else 1,
                                           -((_PURITY_CACHE.get(ip) or {}).get("score") or -1)))
    _to_score=[ip for ip in _ips_sorted if ip not in _PURITY_CACHE][:2500]
    print(f"server purity pre-check {len(_to_score)} new IPs (cache {len(_PURITY_CACHE)})",flush=True)
    _pre={ip:_PURITY_CACHE.get(ip) for ip in _ips}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for ip,info in ex.map(purity_for_ip,_to_score): _pre[ip]=info
    for i in alive:
        h=_host.get(i["ip"]) or {}
        i["_nonhost"]=0 if (h and not h.get("hosting")) else 1
    _scored=[v for v in _pre.values() if v and v["score"] is not None]
    print(f"server purity scored {len(_scored)}/{len(_ips)} >=90:{sum(1 for v in _scored if v['score']>=90)} >=80:{sum(1 for v in _scored if v['score']>=80)}",flush=True)
    _prev,_force,_lt=load_retained_state()
    _prev_keys={_endpoint_key(e["proxy"]) for e in _prev+_force if (e.get("proxy") or {}).get("server")}
    def _prio(i):
        info=_pre.get(i["ip"]) or {}
        sc=info.get("score") or -1
        nm=str(i["proxy"].get("name",""))
        res=0 if ("residential" in i["src"] or "家宽" in nm) else 1
        prev=0 if _endpoint_key(i["proxy"]) in _prev_keys or i.get("pool") else 1
        cum=0 if i.get("cumulative") else 1
        return (cum,prev,-sc,i.get("_nonhost",1),res,-i.get("seen",1),i.get("latency_ms") or 9999)
    alive.sort(key=_prio)
    _perip={}; _div=[]
    for i in alive:
        if i.get("cumulative"):
            _div.append(i); continue  # baseline retest is never capped away
        n=_perip.get(i["ip"],0)
        if n<4: _div.append(i); _perip[i["ip"]]=n+1
    alive=_div[:4500]
    # Baseline entries whose TCP probe failed still get the real mihomo
    # retest: one transient probe must not demote an accumulated node.
    _in_ids={id(i) for i in alive}
    _cum_tcp_fail=[i for i in items if i.get("cumulative") and id(i) not in _in_ids]
    if _cum_tcp_fail:
        print(f"cumulative tcp-fail still retested via mihomo: {len(_cum_tcp_fail)}",flush=True)
        alive=_cum_tcp_fail+alive
    print(f"mihomo cap {len(alive)} top server scores {[(_pre.get(i['ip']) or {}).get('score') for i in alive[:20]]}",flush=True)
    # Dedicated light-load retest for the baseline first (29 entries in
    # their own mihomo shards, not competing with ~4500 candidates for
    # delay-test slots); missed entries get a second chance inside the
    # main test below.
    _cum_input=[i for i in alive if i.get("cumulative")]
    _cum_real=mihomo_test(_cum_input) if _cum_input else []
    _cum_passed_ids={id(i) for i in _cum_real}
    print(f"cumulative dedicated retest passed {len(_cum_real)}/{len(_cum_input)}",flush=True)
    _main_input=[i for i in alive if id(i) not in _cum_passed_ids]
    alive = _cum_real + mihomo_test(_main_input)
    for i in alive:
        i["ip"] = i.get("exit_ip") or i["ip"]
        i["latency_ms"] = i.get("delay_ms", i.get("latency_ms"))
    ips = sorted({i["ip"] for i in alive if i.get("ip")})
    print(f"purity check {len(ips)} unique IPs")
    purity = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for ip, info in ex.map(purity_for_ip, ips):
            purity[ip] = info
    scored = [v for v in purity.values() if v and v["score"] is not None]
    print(f"purity scored {len(scored)}/{len(ips)}",
          "HK geo:", sum(1 for v in scored if v["country"] == "HK"),
          f"score>={MIN_SCORE}:", sum(1 for v in scored if v["score"] >= MIN_SCORE))

    def sort_key(i):
        return (0 if i.get("ip_type") == "residential" else 1,
                -i["score"], -i["seen"],
                0 if str(i["proxy"].get("type", "")).lower() == "anytls" else 1,
                i["latency_ms"] if i["latency_ms"] is not None else 9999)

    # ipfinal geo often labels HK ISPs as CN; org name is the better HK signal.
    # CDN-fronted / reserved server IPs hide the real exit: never premium.
    HK_ORG_RE = re.compile(
        r"hong kong|\bHKT\b|pccw|hkbn|hgc|smartone|cmhk|china mobile hong|"
        r"hkix|\bHK\b", re.I)
    premium, backup, lifeline = [], [], []
    for i in alive:
        info = purity.get(i["ip"])
        if not info or info["score"] is None:
            continue
        i.update(info)
        org = str(info.get("org") or "")
        hk_exit = info["country"] == "HK" or bool(HK_ORG_RE.search(org))
        hidden_exit = (info.get("ip_type") == "rsv"
                       or "cloudflare" in org.lower())
        i["hk_exit"] = hk_exit and not hidden_exit
        if hidden_exit:
            continue
        if info["score"] >= MIN_SCORE:
            premium.append(i)
        elif info["score"] >= BACKUP_MIN_SCORE:
            backup.append(i)
    premium.sort(key=sort_key)
    backup.sort(key=sort_key)
    lifeline.sort(key=sort_key)
    premium, backup, lifeline = (premium[:TARGET_MAX], backup[:BACKUP_MAX],
                                 lifeline[:LIFELINE_MAX])
    print(f"PREMIUM {len(premium)} BACKUP {len(backup)} LIFELINE {len(lifeline)}")
    for tag, group in (("精选", premium), ("备用", backup), ("保命", lifeline)):
        for i in group:
            print(f"  [{tag}] {i['src']} {i['proxy'].get('type')} "
                  f"score={i['score']} geo={i['country']} type={i['ip_type']} "
                  f"org={i['org']} lat={i['latency_ms']} seen={i['seen']}")
    # Retained-pending-test (Wei 2026-12-30): prev premium/backup that
    # dropped out this round stay one more round, labelled 保留待测, in
    # their own select group only -- never in auto-select. Strict lines
    # unchanged. Next round they are gone (state prev is rewritten below).
    prev_entries, force_entries, longterm_entries = load_retained_state()
    # A baseline premium node that only requalifies as backup this round
    # (purity dip) stays published as premium-cumulative, not demoted:
    # tier erosion by single-round score fluctuation is exactly the
    #刷掉 failure Wei ordered fixed. It is labelled not-requalified and
    # kept out of auto-select, so nothing is passed off as fresh premium.
    _cum_premium_keys = {_endpoint_key(e["proxy"]) for e in cumulative_entries
                         if e.get("tier") == "premium"
                         and (e.get("proxy") or {}).get("server")}
    _demoted = [i for i in backup
                if _endpoint_key(i["proxy"]) in _cum_premium_keys]
    if _demoted:
        print(f"cumulative premium purity-dip kept in premium tier: {len(_demoted)}")
        backup = [i for i in backup
                  if _endpoint_key(i["proxy"]) not in _cum_premium_keys]
    cumulative_retained = compute_cumulative_retained(
        cumulative_entries, (premium, backup, lifeline))
    _cum_keys = {_endpoint_key(e["proxy"]) for e in cumulative_entries
                 if (e.get("proxy") or {}).get("server")}
    # Baseline entries are protected by the cumulative group below; do not
    # also spend the one-round retained slots on them.
    prev_entries = [e for e in prev_entries
                    if _endpoint_key(e.get("proxy") or {}) not in _cum_keys]
    retained, passed_keys = compute_retained(
        prev_entries, force_entries, (premium, backup, lifeline), longterm_entries)
    print(f"CUMULATIVE baseline {len(cumulative_entries)} "
          f"requalified {len(cumulative_entries) - len(cumulative_retained)} "
          f"cumulative-retained {len(cumulative_retained)}")
    for e in cumulative_retained:
        print(f"  [累积保留] {e.get('src')} {(e.get('proxy') or {}).get('type')} "
              f"orig_score={e.get('score')} tier={e.get('tier')}")
    force_keys = {_endpoint_key(e["proxy"]) for e in force_entries + longterm_entries
                  if (e.get("proxy") or {}).get("server")}
    if force_keys:
        premium = [i for i in premium if _endpoint_key(i["proxy"]) not in force_keys]
        backup = [i for i in backup if _endpoint_key(i["proxy"]) not in force_keys]
        lifeline = [i for i in lifeline if _endpoint_key(i["proxy"]) not in force_keys]
    print(f"RETAINED {len(retained)} (prev {len(prev_entries)} force {len(force_entries)} longterm {len(longterm_entries)})")
    for e in retained:
        print(f"  [保留待测] {e.get('src')} {(e.get('proxy') or {}).get('type')} score={e.get('score')}")
    if not premium and not backup and not lifeline:
        try:
            _cache={k:v for k,v in _PURITY_CACHE.items() if v and v.get("score") is not None}
            with open(f"purity_cache{_SLICE}.json","w",encoding="utf-8") as f: json.dump(_cache,f,ensure_ascii=False)
            print(f"purity cache saved {len(_cache)} (zero-pass round)")
        except Exception: pass
        print(f"ERROR: 0 nodes passed; keeping existing {OUTPUT} untouched")
        return 1

    # update history pool with premium passers; keep recent pool entries
    new_pool = {}
    for e in pool:
        pr = e.get("proxy") or {}
        key = (str(pr.get("server", "")).lower(), str(pr.get("port", "")),
               str(pr.get("type", "")).lower())
        try:
            age = (datetime.date.fromisoformat(today)
                   - datetime.date.fromisoformat(e.get("last_pass", today))).days
        except Exception:
            age = 99
        if age <= 7:
            new_pool[key] = e
    for i in premium:
        pr = i["proxy"]
        key = (str(pr.get("server", "")).lower(), str(pr.get("port", "")),
               str(pr.get("type", "")).lower())
        old = new_pool.get(key, {})
        new_pool[key] = {
            "src": i["src"], "proxy": pr, "seen": i["seen"],
            "first_seen": old.get("first_seen", today),
            "last_pass": today,
            "pass_days": old.get("pass_days", 0) + (0 if old.get("last_pass") == today else 1),
            "score": i["score"],
        }
    with open(POOL_FILE, "w", encoding="utf-8") as f:
        json.dump(list(new_pool.values())[:200], f, ensure_ascii=False)
    print(f"pool saved {min(len(new_pool), 200)}")
    # Next round's prev = this round's premium/backup (incl. a force node
    # that actually passed, so a later drop still gets its retained round).
    next_prev, _seen = [], set()
    for i in premium + backup:
        k = _endpoint_key(i["proxy"])
        if k not in _seen:
            next_prev.append({"proxy": i["proxy"], "src": i["src"], "score": i["score"]})
            _seen.add(k)
    for e in force_entries:
        pr = e.get("proxy") or {}
        k = _endpoint_key(pr)
        if k in passed_keys and k not in _seen:
            next_prev.append(e); _seen.add(k)
    with open(RETAINED_FILE, "w", encoding="utf-8") as f:
        json.dump({"prev": next_prev, "force": [], "longterm": longterm_entries}, f, ensure_ascii=False)
    print(f"retained state saved prev={len(next_prev)}")
    merged_cumulative = merge_cumulative(
        cumulative_entries, premium, backup, today)
    with open(CUMULATIVE_FILE, "w", encoding="utf-8") as f:
        json.dump({"entries": merged_cumulative, "updated": today,
                   "protected_until": "wei_device_test_or_removal"},
                  f, ensure_ascii=False)
    print(f"cumulative baseline saved {len(merged_cumulative)} "
          f"(was {len(cumulative_entries)})")
    try:
        _cache={k:v for k,v in _PURITY_CACHE.items() if v and v.get("score") is not None}
        with open(f"purity_cache{_SLICE}.json","w",encoding="utf-8") as f: json.dump(_cache,f,ensure_ascii=False)
        print(f"purity cache saved {len(_cache)}")
    except Exception as e: print("purity cache save fail",e)

    proxies, premium_names, backup_names, lifeline_names = [], [], [], []
    for tag, group, names_out in (("精选", premium, premium_names),
                                  ("备用", backup, backup_names),
                                  ("保命", lifeline, lifeline_names)):
        for n, i in enumerate(group, 1):
            q = dict(i["proxy"])
            q["name"] = (f"🌍 全球{tag}{n:02d} | {i['src']} | {q.get('type')} "
                         f"| {i.get('country')} | 纯净{i['score']}")
            proxies.append(q)
            names_out.append(q["name"])
    retained_names = []
    for n, e in enumerate(retained, 1):
        q = dict(e["proxy"])
        if e.get("longterm"):
            q["name"] = (f"🌍 全球长期保留{n:02d} | {e.get('src', 'prev')} | "
                         f"{q.get('type')} | 纯净{e.get('score')} | 手机实测活·敏感账号别走")
        else:
            q["name"] = (f"🌍 全球保留待测{n:02d} | {e.get('src', 'prev')} | "
                         f"{q.get('type')} | 纯净{e.get('score')}")
        proxies.append(q)
        retained_names.append(q["name"])
    # Baseline entries that missed this round's retest keep their
    # accumulated tier (premium stays in the premium group, backup in the
    # backup group) with an explicit not-requalified label and their
    # original score, so one weak cloud round cannot shrink the published
    # premium count Wei is waiting to device-test. They are excluded from
    # auto-select below: only this round's requalified nodes auto-route.
    cumulative_names, cum_premium_names, cum_backup_names = [], [], []
    for tag, tier, names_out in (("精选", "premium", cum_premium_names),
                                 ("备用", "backup", cum_backup_names)):
        group = [e for e in cumulative_retained if e.get("tier") == tier]
        for n, e in enumerate(group, 1):
            q = dict(e["proxy"])
            q["name"] = (f"🌍 全球{tag}累积{n:02d} | {e.get('src', 'cumulative')} | "
                         f"{q.get('type')} | 原分{e.get('score')} | "
                         f"累积基线·本轮未过复测·待实测")
            proxies.append(q)
            names_out.append(q["name"])
            cumulative_names.append(q["name"])
    auto = premium_names or backup_names
    config = {
        "mixed-port": 7890, "allow-lan": True, "mode": "rule",
        "log-level": "info", "ipv6": False,
        "proxies": proxies,
        "proxy-groups": [
            {"name": "🌍 全球高纯净", "type": "select",
             "proxies": ["♻️ 自动选择", "⭐ 精选组", "🧰 备用组", "🆘 保命组"]
                        + (["🕐 保留待测组"] if retained_names else [])
                        + premium_names + cum_premium_names
                        + backup_names + cum_backup_names + lifeline_names
                        + retained_names},
            {"name": "♻️ 自动选择", "type": "url-test", "proxies": auto,
             "url": "http://www.gstatic.com/generate_204",
             "interval": 300, "tolerance": 50},
            {"name": "⭐ 精选组", "type": "select",
             "proxies": (premium_names + cum_premium_names) or backup_names},
            {"name": "🧰 备用组", "type": "select",
             "proxies": (backup_names + cum_backup_names) or premium_names},
            {"name": "🆘 保命组", "type": "select",
             "proxies": lifeline_names or backup_names or premium_names},
        ] + ([{"name": "🕐 保留待测组", "type": "select",
               "proxies": retained_names}] if retained_names else []),
        "rules": ["MATCH,🌍 全球高纯净"],
    }
    now = datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")
    header = ("# Global clean nodes (premium = real-connect + exit + ipfinal purity"
              f">={MIN_SCORE}; backup = purity>={BACKUP_MIN_SCORE})\n"
              f"# Updated: {now} Asia/Shanghai | "
              f"premium {len(premium) + len(cum_premium_names)} "
              f"(requalified {len(premium)} cumulative {len(cum_premium_names)}) "
              f"backup {len(backup) + len(cum_backup_names)} "
              f"(requalified {len(backup)} cumulative {len(cum_backup_names)}) "
              f"lifeline {len(lifeline)} retained {len(retained)} "
              f"cumulative_baseline {len(merged_cumulative)} "
              f"| candidates {len(items)} alive {len(alive)}\n")
    text = header + yaml.safe_dump(config, allow_unicode=True,
                                   sort_keys=False, width=1000)
    d = yaml.safe_load(text)
    names = [p["name"] for p in d["proxies"]]
    assert len(names) == (len(premium) + len(backup) + len(lifeline)
                          + len(retained) + len(cumulative_retained)) \
        and len(set(names)) == len(names)
    for p in d["proxies"]:
        assert p.get("server") and p.get("port") and p.get("type"), p
    _auto = next(g for g in d["proxy-groups"] if g["name"] == "♻️ 自动选择")
    assert not (set(_auto["proxies"]) & set(retained_names)), "retained in auto-select"
    assert not (set(_auto["proxies"]) & set(cumulative_names)), "cumulative-retained in auto-select"
    with open(OUTPUT, "w", encoding="utf-8") as f:
        f.write(text)
    print("OK", OUTPUT, "bytes", len(text.encode("utf-8")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
