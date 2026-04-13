import json
import os
from pathlib import Path

from dotenv import load_dotenv
from eth_account import Account
from web3 import Web3
from web3.exceptions import ContractLogicError


load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[1]
BLOCKCHAIN_DIR = BASE_DIR / "blockchain"
ARTIFACT_PATH = (
    BLOCKCHAIN_DIR / "artifacts" / "contracts" / "ColdChainTraceability.sol" / "ColdChainTraceability.json"
)
DEPLOYMENT_PATH = BLOCKCHAIN_DIR / "artifacts" / "deployment.json"

DEFAULT_RPC_URL = os.getenv("WEB3_PROVIDER_URI", "http://127.0.0.1:8545")
DEFAULT_CHAIN_ID = int(os.getenv("CHAIN_ID", "31337"))
DEFAULT_PRIVATE_KEY = os.getenv(
    "PRIVATE_KEY",
    "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80",
)
DEFAULT_CONTRACT_ADDRESS = os.getenv(
    "CONTRACT_ADDRESS",
    "0x5FbDB2315678afecb367f032d93F642f64180aa3",
)

STATUS_MAP = {
    0: "CREATED",
    1: "IN_TRANSIT",
    2: "VIOLATED",
    3: "DELIVERED",
    4: "REJECTED",
}

EVENT_TYPE_MAP = {
    0: "BATCH_CREATED",
    1: "CHECKPOINT",
    2: "VIOLATION",
    3: "DELIVERED",
    4: "REJECTED",
}


class BlockchainClient:
    def __init__(self, rpc_url=DEFAULT_RPC_URL, private_key=DEFAULT_PRIVATE_KEY, chain_id=DEFAULT_CHAIN_ID):
        self.rpc_url = rpc_url
        self.private_key = private_key
        self.chain_id = chain_id
        self.account = Account.from_key(self.private_key)
        self.w3 = Web3(Web3.HTTPProvider(self.rpc_url, request_kwargs={"timeout": 10}))
        self.contract = None
        self.contract_address = None
        self.abi = None
        self.refresh()

    def refresh(self):
        if not self.w3.is_connected():
            self.contract = None
            return False

        metadata = self._load_contract_metadata()
        self.abi = metadata["abi"]
        self.contract_address = metadata["address"]

        if not self.abi or not self.contract_address:
            self.contract = None
            return False

        self.contract = self.w3.eth.contract(
            address=Web3.to_checksum_address(self.contract_address),
            abi=self.abi,
        )

        if self.w3.eth.get_code(Web3.to_checksum_address(self.contract_address)) in (b"", b"\x00"):
            self.contract = None
            return False

        return True

    def is_ready(self):
        return self.refresh()

    def _load_contract_metadata(self):
        abi = None
        address = None

        if DEPLOYMENT_PATH.exists():
            deployment = json.loads(DEPLOYMENT_PATH.read_text(encoding="utf-8"))
            abi = deployment.get("abi")
            address = deployment.get("address")

        if ARTIFACT_PATH.exists() and abi is None:
            artifact = json.loads(ARTIFACT_PATH.read_text(encoding="utf-8"))
            abi = artifact.get("abi")

        return {
            "abi": abi,
            "address": address or DEFAULT_CONTRACT_ADDRESS,
        }

    def _require_contract(self):
        if not self.is_ready():
            raise RuntimeError("Hardhat node or deployment metadata is not ready.")
        return self.contract

    def _to_bytes32(self, value):
        return Web3.to_bytes(hexstr=value)

    def _to_hex(self, value):
        return Web3.to_hex(value)

    def _send_transaction(self, function_call):
        self._require_contract()
        nonce = self.w3.eth.get_transaction_count(self.account.address, "pending")
        gas_estimate = function_call.estimate_gas({"from": self.account.address})

        transaction = function_call.build_transaction(
            {
                "from": self.account.address,
                "nonce": nonce,
                "chainId": self.chain_id,
                "gas": gas_estimate + 50000,
                "gasPrice": self.w3.eth.gas_price,
            }
        )

        signed_transaction = self.w3.eth.account.sign_transaction(transaction, private_key=self.private_key)
        tx_hash = self.w3.eth.send_raw_transaction(signed_transaction.raw_transaction)
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)

        if receipt.status != 1:
            raise RuntimeError("Blockchain transaction failed.")

        return receipt.transactionHash.hex()

    def batch_exists(self, batch_id):
        contract = self._require_contract()
        return contract.functions.hasBatch(batch_id).call()

    def create_batch(self, batch, batch_hash, actor, evidence_uri, event_hash):
        contract = self._require_contract()
        function_call = contract.functions.createBatch(
            batch["batchId"],
            batch["productName"],
            batch["manufacturer"],
            int(batch["minTemp"]),
            int(batch["maxTemp"]),
            self._to_bytes32(batch_hash),
            actor,
            evidence_uri,
            self._to_bytes32(event_hash),
        )
        return self._send_transaction(function_call)

    def record_checkpoint(self, batch_id, actor, temperature, evidence_uri, event_hash, notes):
        contract = self._require_contract()
        function_call = contract.functions.recordCheckpoint(
            batch_id,
            actor,
            int(temperature),
            evidence_uri,
            self._to_bytes32(event_hash),
            notes,
        )
        return self._send_transaction(function_call)

    def record_violation(self, batch_id, actor, temperature, evidence_uri, event_hash, notes):
        contract = self._require_contract()
        function_call = contract.functions.recordViolation(
            batch_id,
            actor,
            int(temperature),
            evidence_uri,
            self._to_bytes32(event_hash),
            notes,
        )
        return self._send_transaction(function_call)

    def confirm_delivery(self, batch_id, actor, evidence_uri, event_hash, notes):
        contract = self._require_contract()
        function_call = contract.functions.confirmDelivery(
            batch_id,
            actor,
            evidence_uri,
            self._to_bytes32(event_hash),
            notes,
        )
        return self._send_transaction(function_call)

    def reject_batch(self, batch_id, actor, evidence_uri, event_hash, notes):
        contract = self._require_contract()
        function_call = contract.functions.rejectBatch(
            batch_id,
            actor,
            evidence_uri,
            self._to_bytes32(event_hash),
            notes,
        )
        return self._send_transaction(function_call)

    def get_batch(self, batch_id):
        contract = self._require_contract()

        try:
            data = contract.functions.getBatch(batch_id).call()
        except ContractLogicError as exc:
            raise RuntimeError(str(exc)) from exc

        return {
            "batchId": data[0],
            "productName": data[1],
            "manufacturer": data[2],
            "minTemp": int(data[3]),
            "maxTemp": int(data[4]),
            "status": STATUS_MAP[int(data[5])],
            "creator": data[6],
            "createdAt": int(data[7]),
            "batchHash": self._to_hex(data[8]),
            "exists": bool(data[9]),
        }

    def get_batch_event_count(self, batch_id):
        contract = self._require_contract()
        return int(contract.functions.getBatchEventCount(batch_id).call())

    def get_batch_event(self, batch_id, index):
        contract = self._require_contract()
        data = contract.functions.getBatchEvent(batch_id, int(index)).call()
        return {
            "eventHash": self._to_hex(data[0]),
            "batchId": data[1],
            "eventType": EVENT_TYPE_MAP[int(data[2])],
            "actor": data[3],
            "timestamp": int(data[4]),
            "evidenceUri": data[5],
            "temperature": int(data[6]),
            "notes": data[7],
        }
