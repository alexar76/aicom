import json, sys
src, out = sys.argv[1], sys.argv[2]
t = open(src, encoding="utf-8").read()
dec = json.JSONDecoder()
i = 1  # after "{"
members, order = {}, []
while True:
    if t[i] == ",": i += 1
    key, j = dec.raw_decode(t, i)          # the member's name
    assert t[j] == ":", (key, t[j:j+5])
    try:
        val, k = dec.raw_decode(t, j + 1)
    except json.JSONDecodeError as e:
        print("TRUNCATED inside member %r, which starts at byte %d (file has %d)" % (key, j + 1, len(t)))
        cut_key, cut_at = key, j + 1
        break
    members[key] = val; order.append(key)
    print("complete member %-22s bytes %d..%d  %s" % (key, j + 1, k, type(val).__name__ + (" len=%d" % len(val) if hasattr(val, "__len__") else "")))
    i = k
    if t[i] == "}": print("file is complete"); cut_key = None; break
acc = members.get("accounts", {})
print("accounts:", len(acc), "| with code:", sum(1 for a in acc.values() if a.get("code", "0x") not in ("0x", "")))
for addr in ("0x5fbdb2315678afecb367f032d93f642f64180aa3", "0xe7f1725e7734ce288f8367e1bb143e90bb3f0512", "0x70997970c51812dc3a010c7d01b50e0d17dc79c8", "0x90f79bf6eb2c4f870365e785982e1f101e93b906", "0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266"):
    a = acc.get(addr) or acc.get(addr.lower())
    print(" ", addr, "| nonce", a and a.get("nonce"), "| code bytes", a and (len(a.get("code", "0x")) - 2) // 2, "| storage slots", a and len(a.get("storage", {})))
print("block:", members.get("block", {}).get("number"), "best_block_number:", members.get("best_block_number"))
for k in ("blocks", "transactions"):
    if k in members: print(k, "kept:", len(members[k]))
json.dump({"order": order, "cut_key": cut_key}, open(out + ".info", "w"))
json.dump(members, open(out, "w"), separators=(",", ":"))
print("wrote", out)
