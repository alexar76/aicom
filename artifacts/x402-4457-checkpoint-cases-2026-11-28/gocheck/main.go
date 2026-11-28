// Independent check of the checkpoint-signature cases posted in x402-foundation/x402#4457
// (gist johnInarti/0e06898fff2aa45c99bcd4b943a5a487). Go standard library only:
// crypto/mldsa, crypto/ed25519, crypto/sha256. Reads vectors.json as data.
package main

import (
	"bytes"
	"crypto/ed25519"
	"crypto/mldsa"
	"crypto/sha256"
	"encoding/base64"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"strconv"
	"strings"
)

type vkey struct {
	name string
	id   [4]byte
	typ  byte
	pub  []byte
	plus int // '+' characters inside the base64 key material
}

func parseVkey(s string) (vkey, error) {
	parts := strings.SplitN(s, "+", 3) // key material is base64 and may contain '+'
	if len(parts) != 3 {
		return vkey{}, fmt.Errorf("not three parts")
	}
	idb, err := hex.DecodeString(parts[1])
	if err != nil || len(idb) != 4 {
		return vkey{}, fmt.Errorf("bad key id")
	}
	raw, err := base64.StdEncoding.DecodeString(parts[2])
	if err != nil || len(raw) < 2 {
		return vkey{}, fmt.Errorf("bad key material: %v", err)
	}
	k := vkey{name: parts[0], typ: raw[0], pub: raw[1:], plus: strings.Count(parts[2], "+")}
	copy(k.id[:], idb)
	h := sha256.New()
	h.Write([]byte(k.name))
	h.Write([]byte{'\n', k.typ})
	h.Write(k.pub)
	if !bytes.Equal(h.Sum(nil)[:4], idb) {
		return vkey{}, fmt.Errorf("key id does not recompute")
	}
	return k, nil
}

type sigResult struct {
	Name   string
	Result string // verified | invalid | ignored (unknown key)
	Type   string
	PQ     bool
}

func u8vec(b []byte) []byte { return append([]byte{byte(len(b))}, b...) }

// checkNote returns the per-signature results and whether the checkpoint body parsed.
func checkNote(note string, keys []vkey) ([]sigResult, error) {
	var text, sigs string
	if i := strings.Index(note, "\n\n"); i >= 0 {
		text, sigs = note[:i+1], note[i+2:]
	} else {
		text, sigs = note, ""
	}
	lines := strings.Split(strings.TrimSuffix(text, "\n"), "\n")
	if len(lines) < 3 {
		return nil, fmt.Errorf("checkpoint body has %d lines", len(lines))
	}
	origin := lines[0]
	size, err := strconv.ParseUint(lines[1], 10, 64)
	if err != nil {
		return nil, err
	}
	root, err := base64.StdEncoding.DecodeString(lines[2])
	if err != nil || len(root) != 32 {
		return nil, fmt.Errorf("bad root")
	}
	var out []sigResult
	for _, l := range strings.Split(sigs, "\n") {
		if l == "" {
			continue
		}
		rest, ok := strings.CutPrefix(l, "— ")
		if !ok {
			return nil, fmt.Errorf("bad signature line")
		}
		sp := strings.LastIndex(rest, " ")
		name := rest[:sp]
		blob, err := base64.StdEncoding.DecodeString(rest[sp+1:])
		if err != nil || len(blob) < 4 {
			return nil, fmt.Errorf("bad signature base64")
		}
		var k *vkey
		for i := range keys {
			if keys[i].name == name && bytes.Equal(keys[i].id[:], blob[:4]) {
				k = &keys[i]
			}
		}
		if k == nil {
			out = append(out, sigResult{Name: name, Result: "ignored (unknown key)"})
			continue
		}
		sig := blob[4:]
		r := sigResult{Name: name, Result: "invalid"}
		switch k.typ {
		case 0x01:
			r.Type = "0x01 Ed25519"
			if ed25519.Verify(k.pub, []byte(text), sig) {
				r.Result = "verified"
			}
		case 0x04:
			r.Type = "0x04 Ed25519 cosignature"
			if len(sig) == 8+64 {
				ts := binary.BigEndian.Uint64(sig[:8])
				msg := fmt.Sprintf("cosignature/v1\ntime %d\n%s", ts, text)
				if ed25519.Verify(k.pub, []byte(msg), sig[8:]) {
					r.Result = "verified"
				}
			}
		case 0x06:
			r.Type, r.PQ = "0x06 ML-DSA-44", true
			if len(sig) > 8 {
				var m []byte
				m = append(m, "subtree/v1\n\x00"...)
				m = append(m, u8vec([]byte(name))...)
				m = append(m, sig[:8]...)
				m = append(m, u8vec([]byte(origin))...)
				m = binary.BigEndian.AppendUint64(m, 0)
				m = binary.BigEndian.AppendUint64(m, size)
				m = append(m, root...)
				pk, err := mldsa.NewPublicKey(mldsa.MLDSA44(), k.pub)
				if err == nil && mldsa.Verify(pk, m, sig[8:], nil) == nil {
					r.Result = "verified"
				}
			}
		default:
			r.Result = "ignored (unsupported type)"
		}
		out = append(out, r)
	}
	return out, nil
}

func noteVerdict(rs []sigResult) string {
	ok := false
	for _, r := range rs {
		if r.Result == "invalid" {
			return "reject"
		}
		if r.Result == "verified" {
			ok = true
		}
	}
	if ok {
		return "accept"
	}
	return "reject"
}

func main() {
	raw, err := os.ReadFile(os.Args[1])
	if err != nil {
		panic(err)
	}
	var v struct {
		Seeds  map[string]string `json:"test_seeds"`
		Vkeys  map[string]string `json:"vkeys"`
		Anchor struct {
			ArtifactDigest string   `json:"artifactDigest"`
			AnchorSeq      uint64   `json:"anchorSeq"`
			TreeSize       uint64   `json:"treeSize"`
			Root           string   `json:"root"`
			InclusionPath  []string `json:"inclusionPath"`
		} `json:"anchor_example"`
		Cases []struct {
			ID      string   `json:"id"`
			Note    string   `json:"note"`
			Trusted []string `json:"trusted_vkeys"`
			Expect  struct {
				Note       string `json:"note"`
				Signatures []struct {
					Name   string `json:"name"`
					Type   string `json:"type"`
					Result string `json:"result"`
					PQ     *bool  `json:"pq"`
				} `json:"signatures"`
			} `json:"expect"`
		} `json:"cases"`
	}
	if err := json.Unmarshal(raw, &v); err != nil {
		panic(err)
	}
	fail := 0
	bad := func(f string, a ...any) { fail++; fmt.Printf("  MISMATCH: "+f+"\n", a...) }

	fmt.Println("== verifier keys")
	for _, n := range []string{"log", "w1", "w2", "w3"} {
		k, err := parseVkey(v.Vkeys[n])
		if err != nil {
			bad("%s: %v", n, err)
			continue
		}
		naive := len(strings.Split(v.Vkeys[n], "+"))
		fmt.Printf("  %-3s type 0x%02x, key %4d bytes, key id recomputes, '+' in key material: %2d, naive split gives %d parts\n",
			n, k.typ, len(k.pub), k.plus, naive)
	}

	fmt.Println("== published seeds give the published keys (keys derived here, not by OpenSSL)")
	seedOf := map[string]string{"log": "log_ed25519", "w1": "w1_mldsa44", "w2": "w2_mldsa44", "w3": "w3_ed25519"}
	for _, n := range []string{"log", "w1", "w2", "w3"} {
		seed, _ := hex.DecodeString(v.Seeds[seedOf[n]])
		k, _ := parseVkey(v.Vkeys[n])
		var pub []byte
		if k.typ == 0x06 {
			sk, err := mldsa.NewPrivateKey(mldsa.MLDSA44(), seed)
			if err != nil {
				bad("%s: %v", n, err)
				continue
			}
			pub = sk.PublicKey().Bytes()
		} else {
			pub = ed25519.NewKeyFromSeed(seed).Public().(ed25519.PublicKey)
		}
		if bytes.Equal(pub, k.pub) {
			fmt.Printf("  %-3s same public key\n", n)
		} else {
			bad("%s: seed gives another public key", n)
		}
	}

	fmt.Println("== cases")
	for _, c := range v.Cases {
		var keys []vkey
		for _, s := range c.Trusted {
			k, err := parseVkey(s)
			if err != nil {
				bad("%s: trusted vkey: %v", c.ID, err)
			}
			keys = append(keys, k)
		}
		rs, err := checkNote(c.Note, keys)
		if err != nil {
			bad("%s: %v", c.ID, err)
			continue
		}
		got := noteVerdict(rs)
		line := fmt.Sprintf("  %-22s note %-6s", c.ID, got)
		if got != c.Expect.Note {
			bad("%s: note %s, file expects %s", c.ID, got, c.Expect.Note)
		}
		if len(rs) != len(c.Expect.Signatures) {
			bad("%s: %d signatures, file expects %d", c.ID, len(rs), len(c.Expect.Signatures))
		} else {
			for i, e := range c.Expect.Signatures {
				r := rs[i]
				if r.Name != e.Name || r.Result != e.Result || (e.Type != "" && r.Type != e.Type) || (e.PQ != nil && *e.PQ != r.PQ) {
					bad("%s: signature %d got %+v, file expects %+v", c.ID, i, r, e)
				}
				line += fmt.Sprintf(" | %s: %s", strings.TrimPrefix(r.Name, "example.com/"), r.Result)
			}
		}
		fmt.Println(line)
	}

	fmt.Println("== deterministic ML-DSA-44 signature recomputed here from the seed (pq-cosigned, witness-pq-1)")
	{
		seed, _ := hex.DecodeString(v.Seeds["w1_mldsa44"])
		sk, _ := mldsa.NewPrivateKey(mldsa.MLDSA44(), seed)
		note := v.Cases[0].Note
		i := strings.Index(note, "\n\n")
		text := note[:i+1]
		lines := strings.Split(strings.TrimSuffix(text, "\n"), "\n")
		size, _ := strconv.ParseUint(lines[1], 10, 64)
		root, _ := base64.StdEncoding.DecodeString(lines[2])
		var blob []byte
		for _, l := range strings.Split(note[i+2:], "\n") {
			if strings.HasPrefix(l, "— example.com/witness-pq-1 ") {
				blob, _ = base64.StdEncoding.DecodeString(l[strings.LastIndex(l, " ")+1:])
			}
		}
		sig := blob[4:]
		var m []byte
		m = append(m, "subtree/v1\n\x00"...)
		m = append(m, u8vec([]byte("example.com/witness-pq-1"))...)
		m = append(m, sig[:8]...)
		m = append(m, u8vec([]byte(lines[0]))...)
		m = binary.BigEndian.AppendUint64(m, 0)
		m = binary.BigEndian.AppendUint64(m, size)
		m = append(m, root...)
		mine, err := sk.SignDeterministic(m, &mldsa.Options{})
		if err != nil {
			bad("sign: %v", err)
		} else if bytes.Equal(mine, sig[8:]) {
			fmt.Printf("  same %d signature bytes\n", len(mine))
		} else {
			bad("deterministic signature differs from the file")
		}
	}

	fmt.Println("== inclusion proof of anchor_example (RFC 9162)")
	{
		d, _ := hex.DecodeString(v.Anchor.ArtifactDigest)
		h := sha256.Sum256(append([]byte{0}, d...))
		node := h[:]
		fn, sn := v.Anchor.AnchorSeq, v.Anchor.TreeSize-1
		okp := true
		for _, p := range v.Anchor.InclusionPath {
			pb, _ := base64.StdEncoding.DecodeString(p)
			if sn == 0 {
				okp = false
				break
			}
			if fn&1 == 1 || fn == sn {
				x := sha256.Sum256(append(append([]byte{1}, pb...), node...))
				node = x[:]
				for fn&1 == 0 && fn != 0 {
					fn >>= 1
					sn >>= 1
				}
			} else {
				x := sha256.Sum256(append(append([]byte{1}, node...), pb...))
				node = x[:]
			}
			fn >>= 1
			sn >>= 1
		}
		want, _ := base64.StdEncoding.DecodeString(v.Anchor.Root)
		if okp && sn == 0 && bytes.Equal(node, want) {
			fmt.Printf("  leaf %d of %d folds to the root in the checkpoint\n", v.Anchor.AnchorSeq, v.Anchor.TreeSize)
		} else {
			bad("inclusion proof does not fold to the root")
		}
	}
	if fail > 0 {
		fmt.Printf("\n%d mismatch(es)\n", fail)
		os.Exit(1)
	}
	fmt.Println("\nall checks agree with the file")
}
