import json,urllib.request,time
RP=["https://base-rpc.publicnode.com"]   # mainnet.base.org refuses the log query
def rpc(m,p,u):
    for i in range(4):
        try:
            q=urllib.request.Request(u,json.dumps(dict(jsonrpc="2.0",id=1,method=m,params=p)).encode(),{"content-type":"application/json","user-agent":"curl/8"})
            r=json.load(urllib.request.urlopen(q,timeout=15))
            if "result" in r: return r["result"]
        except Exception: pass
        time.sleep(1)
    raise SystemExit("rpc failed "+m+" "+u)
U="0x833589fcd6edb6e08f4c7c32d4f71b54bda02913";B="0x428f2be4327908948e3b1915c55ddf8fa6bf73cc";S="0xf47161fbb56d0d910a17e503c8292903f41bbae2"
T="0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef";AU="0x98de503528ee59b575ef0c0a2576a82497bfc029a5685b209e9ec333479b10a5"
pad=lambda a:"0x"+a[2:].rjust(64,"0")
tx=[("payment","0xea8050cd53cd4a9f0bb85fd26029aefa5d26f9596f9488b4c5f382a247ef5cbc",B,S,"0xc7226798168ab13cdbbdd8c49b3e2e1db0ae2cdc0f66c3f36358502a3d5a9aaf"),
("refund","0xf275f74566b531fd83a0f254e837e5395aa46e7e83a9761fefb24b057959a702",S,B,"0x802b0fafa2c5db860f9d1eb92fbc2ddd38fe5e333189487576e9224a8e97a7e3")]
for u in RP:
    fin=int(rpc("eth_getBlockByNumber",["finalized",False],u)["number"],16); print(u,"chain",int(rpc("eth_chainId",[],u),16),"finalized",fin); bl=[]
    for n,h,f,t,nonce in tx:
        r=rpc("eth_getTransactionReceipt",[h],u); b=int(r["blockNumber"],16); bl.append(b)
        L=[x for x in r["logs"] if x["address"].lower()==U]
        tr=[x for x in L if x["topics"][0]==T]; au=[x for x in L if x["topics"][0]==AU]
        print(n,"status",r["status"],"block",b,"final",b<=fin,"transfers",len(tr),"from/to ok",tr[0]["topics"][1]==pad(f) and tr[0]["topics"][2]==pad(t),"units",int(tr[0]["data"],16),"nonce ok",len(au)==1 and au[0]["topics"][2]==nonce and au[0]["topics"][1]==pad(f),"gas paid by",r["from"] in (B,S) and "OURS" or "facilitator")
    lo,hi=hex(bl[0]-50),hex(bl[1]+50); bal=lambda a,k:int(rpc("eth_call",[{"to":U,"data":"0x70a08231"+a[2:].rjust(64,"0")},k],u),16)/1e6
    out=rpc("eth_getLogs",[dict(address=U,topics=[T,pad(B)],fromBlock=lo,toBlock=hi)],u); inn=rpc("eth_getLogs",[dict(address=U,topics=[T,None,pad(B)],fromBlock=lo,toBlock=hi)],u)
    print("ARGUS transfers near: out",len(out),"in",len(inn),"| balances now ARGUS",bal(B,"latest"),"seller",bal(S,"latest"))
