from copy import deepcopy


MOCK_BATCHES = [
    {
        "batchId": "VAC2026-001",
        "productName": "COVID-19 Vaccine Alpha",
        "manufacturer": "VN Pharma Biologics",
        "minTemp": 2,
        "maxTemp": 8,
        "status": "IN_TRANSIT",
        "creator": "VN Pharma Biologics",
        "createdAt": "2026-04-01T08:00:00Z",
        "batchHash": "",
        "blockchainTxHashes": [],
        "events": [
            {
                "eventType": "BATCH_CREATED",
                "actor": "VN Pharma Biologics",
                "timestamp": "2026-04-01T08:00:00Z",
                "evidenceUri": "ipfs://vac2026-001/create",
                "temperature": None,
                "notes": "Prototype seed creation",
                "eventHash": "",
                "txHash": ""
            },
            {
                "eventType": "CHECKPOINT",
                "actor": "Cold Storage Hub A",
                "timestamp": "2026-04-01T12:00:00Z",
                "evidenceUri": "ipfs://vac2026-001/checkpoint-1",
                "temperature": 5,
                "notes": "Warehouse checkpoint within safe range",
                "eventHash": "",
                "txHash": ""
            }
        ]
    },
    {
        "batchId": "VAC2026-002",
        "productName": "Hepatitis Vaccine Beta",
        "manufacturer": "VN Pharma Biologics",
        "minTemp": 2,
        "maxTemp": 8,
        "status": "VIOLATED",
        "creator": "VN Pharma Biologics",
        "createdAt": "2026-04-02T09:30:00Z",
        "batchHash": "",
        "blockchainTxHashes": [],
        "events": [
            {
                "eventType": "BATCH_CREATED",
                "actor": "VN Pharma Biologics",
                "timestamp": "2026-04-02T09:30:00Z",
                "evidenceUri": "ipfs://vac2026-002/create",
                "temperature": None,
                "notes": "Prototype seed creation",
                "eventHash": "",
                "txHash": ""
            },
            {
                "eventType": "CHECKPOINT",
                "actor": "Transit Vehicle 02",
                "timestamp": "2026-04-02T13:45:00Z",
                "evidenceUri": "ipfs://vac2026-002/checkpoint-1",
                "temperature": 6,
                "notes": "Checkpoint before incident",
                "eventHash": "",
                "txHash": ""
            },
            {
                "eventType": "VIOLATION",
                "actor": "Quality Inspector",
                "timestamp": "2026-04-02T16:20:00Z",
                "evidenceUri": "ipfs://vac2026-002/violation",
                "temperature": 12,
                "notes": "Container exceeded maximum threshold",
                "eventHash": "",
                "txHash": ""
            }
        ]
    },
    {
        "batchId": "VAC2026-003",
        "productName": "Influenza Vaccine Gamma",
        "manufacturer": "MedLab Hanoi",
        "minTemp": 2,
        "maxTemp": 8,
        "status": "REJECTED",
        "creator": "MedLab Hanoi",
        "createdAt": "2026-04-03T07:15:00Z",
        "batchHash": "",
        "blockchainTxHashes": [],
        "events": [
            {
                "eventType": "BATCH_CREATED",
                "actor": "MedLab Hanoi",
                "timestamp": "2026-04-03T07:15:00Z",
                "evidenceUri": "ipfs://vac2026-003/create",
                "temperature": None,
                "notes": "Prototype seed creation",
                "eventHash": "",
                "txHash": ""
            },
            {
                "eventType": "CHECKPOINT",
                "actor": "Transit Vehicle 07",
                "timestamp": "2026-04-03T11:00:00Z",
                "evidenceUri": "ipfs://vac2026-003/checkpoint-1",
                "temperature": 9,
                "notes": "Borderline checkpoint before rejection",
                "eventHash": "",
                "txHash": ""
            },
            {
                "eventType": "VIOLATION",
                "actor": "Quality Inspector",
                "timestamp": "2026-04-03T12:30:00Z",
                "evidenceUri": "ipfs://vac2026-003/violation",
                "temperature": 14,
                "notes": "Severe breach detected",
                "eventHash": "",
                "txHash": ""
            },
            {
                "eventType": "REJECTED",
                "actor": "Regulatory Inspector",
                "timestamp": "2026-04-03T13:10:00Z",
                "evidenceUri": "ipfs://vac2026-003/rejected",
                "temperature": None,
                "notes": "Batch rejected after audit",
                "eventHash": "",
                "txHash": ""
            }
        ]
    }
]

MOCK_LOGS = [
    {
        "batchId": "VAC2026-001",
        "timestamp": "2026-04-01T08:30:00Z",
        "temperature": 4,
        "location": "Factory Cold Room",
        "status": "normal",
        "evidenceUri": "ipfs://vac2026-001/log-1"
    },
    {
        "batchId": "VAC2026-001",
        "timestamp": "2026-04-01T11:15:00Z",
        "temperature": 5,
        "location": "Dispatch Dock",
        "status": "normal",
        "evidenceUri": "ipfs://vac2026-001/log-2"
    },
    {
        "batchId": "VAC2026-002",
        "timestamp": "2026-04-02T10:00:00Z",
        "temperature": 6,
        "location": "Factory Cold Room",
        "status": "normal",
        "evidenceUri": "ipfs://vac2026-002/log-1"
    },
    {
        "batchId": "VAC2026-002",
        "timestamp": "2026-04-02T16:10:00Z",
        "temperature": 12,
        "location": "Transit Vehicle 02",
        "status": "violation",
        "evidenceUri": "ipfs://vac2026-002/log-2"
    },
    {
        "batchId": "VAC2026-003",
        "timestamp": "2026-04-03T09:15:00Z",
        "temperature": 7,
        "location": "Factory Loading Bay",
        "status": "normal",
        "evidenceUri": "ipfs://vac2026-003/log-1"
    },
    {
        "batchId": "VAC2026-003",
        "timestamp": "2026-04-03T12:20:00Z",
        "temperature": 14,
        "location": "Transit Vehicle 07",
        "status": "violation",
        "evidenceUri": "ipfs://vac2026-003/log-2"
    }
]


def get_initial_batches():
    return deepcopy(MOCK_BATCHES)


def get_initial_logs():
    return deepcopy(MOCK_LOGS)
