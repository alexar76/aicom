import os, ssl, urllib.request, urllib.error
u = os.environ["HISTOR_SANDBOX_URL"].rstrip("/") + "/no-such-path"
r = urllib.request.Request(u, headers={"Authorization": "Bearer " + os.environ["HISTOR_SANDBOX_TOKEN"]})
c = ssl.create_default_context(); c.check_hostname = False; c.verify_mode = ssl.CERT_NONE
try:
    print(urllib.request.urlopen(r, context=c, timeout=10).status)
except urllib.error.HTTPError as e:
    print(e.code)
