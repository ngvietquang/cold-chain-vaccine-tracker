import json

from web3 import Web3


def _normalize(data):
    if isinstance(data, dict):
        return {key: _normalize(data[key]) for key in sorted(data.keys())}
    if isinstance(data, list):
        return [_normalize(item) for item in data]
    return data


def generate_hash(data):
    normalized = _normalize(data)
    serialized = json.dumps(normalized, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return Web3.keccak(text=serialized).hex()


def verify_hash(data, hash_value):
    if not hash_value:
        return False
    return generate_hash(data).lower() == hash_value.lower()
