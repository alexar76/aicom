"""Lists aimarket-tee in the hub's plugin catalogue. It adds no route and no invoke hook: the package is a library."""

from aimarket_hub.plugin import HubPlugin
from aimarket_tee.tee_attestation import *


class TEEPlugin(HubPlugin):
    name = "aimarket-tee"
    version = "3.0.0"
    description = "Library: checks AWS Nitro Enclaves attestation documents and signs receipts for calls run inside an enclave"
    homepage = "https://github.com/alexar76/aimarket-plugins"
    category = "security"
