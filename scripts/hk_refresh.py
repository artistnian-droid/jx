#!/usr/bin/env python3
"""Aggregate Hong Kong nodes from public subscriptions into hk.yaml.

Runs in GitHub Actions (see .github/workflows/hk-refresh.yml).
Fetches public Clash subscriptions, keeps Hong Kong-named nodes,
dedupes by (server, port, type), takes the first 120 in source
priority order and writes a Clash config. If fewer than 120 unique
Hong Kong endpoints are found, exits non-zero WITHOUT touching
hk.yaml, so a bad upstream day never shrinks the subscription.
"""
import collections
import datetime
import re
import sys
import urllib.request

import yaml

TARGET = 120
OUTPUT = sys.argv[1] if len(sys.argv) > 1 else "hk.yaml"

SOURCES = [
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
]

HK_RE = re.compile(r"香港|hong\s*kong|🇭🇰|\bHK\b|\bHKG\b|-HK|_HK|HK-|HK_", re.I)


def fetch_hk():
    allp = {}
    for name, url in SOURCES:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "ignore")
            doc = yaml.safe_load(data)
            proxies = (doc or {}).get("proxies") or []
            hk = [p for p in proxies
                  if isinstance(p, dict) and HK_RE.search(str(p.get("name", "")))]
            # by-country shards: all are HK even if name lacks marker
            if name.endswith("-HK"):
                hk = [p for p in proxies if isinstance(p, dict)]
            new = 0
            for p in hk:
                if not (p.get("server") and p.get("port") and p.get("type")):
                    continue
                key = (str(p.get("server", "")).lower(),
                       str(p.get("port", "")),
                       str(p.get("type", "")).lower())
                if key not in allp:
                    allp[key] = (name, p)
                    new += 1
            print(f"{name}: total={len(proxies)} hk={len(hk)} new_endpoint={new}")
        except Exception as e:  # one dead source must not kill the run
            print(f"{name}: FAIL {type(e).__name__} {e}")
    print("TOTAL unique hk endpoints:", len(allp))
    print(collections.Counter(v[0] for v in allp.values()))
    return list(allp.values())


def main():
    items = fetch_hk()
    if len(items) < TARGET:
        print(f"ERROR: only {len(items)} unique HK endpoints (< {TARGET}); "
              f"keeping existing {OUTPUT} untouched")
        return 1
    sel = items[:TARGET]
    print(len(sel), collections.Counter(s for s, _ in sel))
    print(collections.Counter(p.get("type") for _, p in sel))

    proxies = []
    for i, (src, p) in enumerate(sel, 1):
        q = dict(p)
        q["name"] = f"🇭🇰 香港{i:02d} | {src} | {q.get('type')}"
        proxies.append(q)
    names = [p["name"] for p in proxies]
    config = {
        "mixed-port": 7890, "allow-lan": True, "mode": "rule",
        "log-level": "info", "ipv6": False,
        "proxies": proxies,
        "proxy-groups": [
            {"name": "🇭🇰 香港节点", "type": "select",
             "proxies": ["♻️ 自动选择"] + names},
            {"name": "♻️ 自动选择", "type": "url-test", "proxies": names,
             "url": "http://www.gstatic.com/generate_204",
             "interval": 300, "tolerance": 50},
        ],
        "rules": ["MATCH,🇭🇰 香港节点"],
    }
    srcs = ", ".join(dict.fromkeys(s for s, _ in sel))
    now = datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")
    header = ("# Hong Kong nodes aggregated from public subscriptions\n"
              f"# Updated: {now} Asia/Shanghai | Count: {len(sel)}\n"
              f"# Sources: {srcs}\n")
    text = header + yaml.safe_dump(config, allow_unicode=True,
                                   sort_keys=False, width=1000)
    # validate roundtrip before writing
    d = yaml.safe_load(text)
    assert len(d["proxies"]) == TARGET and len(set(names)) == TARGET
    for p in d["proxies"]:
        assert p.get("server") and p.get("port") and p.get("type"), p
    with open(OUTPUT, "w", encoding="utf-8") as f:
        f.write(text)
    print("OK", OUTPUT, "bytes", len(text.encode("utf-8")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
