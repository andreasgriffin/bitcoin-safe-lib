import logging

import bdkpython as bdk
from hwilib.descriptor import Descriptor, PubkeyProvider, parse_descriptor

from bitcoin_safe_lib.util import network_kind

logger = logging.getLogger(__name__)


def get_all_pubkey_providers(hwi_descriptor: Descriptor) -> list[PubkeyProvider]:
    pubkey_providers = hwi_descriptor.pubkeys.copy()
    for subdescriptor in hwi_descriptor.subdescriptors:
        pubkey_providers += get_all_pubkey_providers(subdescriptor).copy()
    return pubkey_providers


def get_adapted_hwi_descriptor(descriptor_str: str, new_derivation_path: str) -> Descriptor:
    hwi_descriptor = parse_descriptor(descriptor_str)
    # HWI parses a derivation suffix only as part of a full key expression. ``00`` is a
    # throwaway hexadecimal key, so ``00/<0;1>/*`` lets HWI turn ``/<0;1>/*`` into its
    # typed deriv_path, ranged, and multipath_len fields without changing any real key.
    # key_expr_index is a key's position in a descriptor (e.g. 1 for the second key in
    # multi(2,key0,key1)). This temporary provider has no descriptor position, so 0 is
    # arbitrary and is not copied to the real providers.
    adapted_path = PubkeyProvider.parse(f"00{new_derivation_path}", key_expr_index=0)
    pubkey_providers = get_all_pubkey_providers(hwi_descriptor)
    for pubkey_provider in pubkey_providers:
        pubkey_provider.deriv_path = adapted_path.deriv_path
        pubkey_provider.ranged = adapted_path.ranged
        pubkey_provider.multipath_len = adapted_path.multipath_len
    return hwi_descriptor


def get_equal_derivation_path(descriptor_str: str) -> list[list[int]] | None:
    "Returns the derivation_path is all derivation_paths are equal. Otherwise None"

    hwi_descriptor = parse_descriptor(descriptor_str)
    pubkey_providers = get_all_pubkey_providers(hwi_descriptor=hwi_descriptor)

    # check that all derivation paths are equal
    derivation_paths = [pubkey_provider.deriv_path for pubkey_provider in pubkey_providers]
    all_equal = all(x == derivation_paths[0] for x in derivation_paths)

    if all_equal:
        return pubkey_providers[0].deriv_path
    else:
        return None


def convert_to_bdk_descriptor(descriptor_str: str, network: bdk.Network) -> bdk.Descriptor:
    # sparrow format for root keys
    # here we replace this
    sparrow_root_key_format = "/m]"
    if sparrow_root_key_format in descriptor_str:
        if "#" in descriptor_str:
            descriptor_str = descriptor_str.split("#")[0]
        descriptor_str = descriptor_str.replace(sparrow_root_key_format, "]")

    return bdk.Descriptor(descriptor_str, network_kind(network))


def convert_to_multipath_descriptor(descriptor_str: str, network: bdk.Network) -> bdk.Descriptor:
    descriptor = convert_to_bdk_descriptor(descriptor_str=descriptor_str, network=network)
    if descriptor.is_multipath():
        return descriptor

    providers = get_all_pubkey_providers(parse_descriptor(str(descriptor)))
    paths = [(provider.deriv_path, provider.ranged) for provider in providers]
    # Sparrow exports descriptors with suffixless extended keys. Continue to support
    # these exports by treating their keys as account keys with /<0;1>/* branches.
    if (
        # No keys to adapt, e.g. a keyless policy such as wsh(after(500000))
        # if supported by the descriptor parser.
        not paths
        # Different suffixes, e.g. multi(2,xpubA/0/*,xpubB/1/*), would be overwritten.
        or not all(path == paths[0] for path in paths)
        # Accept only suffixless keys, /0/*, or /1/*; reject e.g. /7/* and /0/5.
        # HWI represents these allowed suffixes as (deriv_path, ranged) pairs.
        or paths[0] not in [(None, False), ([[0]], True), ([[1]], True)]
        # A fixed public key, e.g. wpkh(02...83), cannot derive child keys.
        or not all(provider.extkey is not None for provider in providers)
    ):
        raise ValueError(
            "Cannot convert descriptor to multipath: all keys must be extended keys with no suffix, "
            "or with the same /0/* or /1/* derivation suffix. Other paths would change the descriptor's addresses."
        )

    return convert_to_bdk_descriptor(
        descriptor_str=get_adapted_hwi_descriptor(
            str(descriptor), new_derivation_path="/<0;1>/*"
        ).to_string(),
        network=network,
    )


def is_valid_descriptor(descriptor_str: str, network: bdk.Network) -> bool:
    try:
        convert_to_multipath_descriptor(descriptor_str=descriptor_str, network=network)
    except Exception:
        return False
    return True


def address_descriptor_from_multipath_descriptor(
    descriptor: bdk.Descriptor, kind: bdk.KeychainKind, address_index: int
) -> str:
    assert descriptor.is_multipath()
    external_int = 0 if kind == bdk.KeychainKind.EXTERNAL else 1
    descriptor_str = str(descriptor.to_single_descriptors()[external_int]).split("#")[0]

    new_derivation_path = f"/{external_int}/{address_index}"
    receive_descriptor = get_adapted_hwi_descriptor(descriptor_str, new_derivation_path=new_derivation_path)
    return receive_descriptor.to_string(hardened_char="'")
