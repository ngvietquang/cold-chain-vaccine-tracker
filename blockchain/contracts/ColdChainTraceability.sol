// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract ColdChainTraceability {
    enum BatchStatus {
        Created,
        InTransit,
        Violated,
        Delivered,
        Rejected
    }

    enum EventType {
        BatchCreated,
        CheckpointRecorded,
        ViolationRecorded,
        Delivered,
        Rejected
    }

    enum Role {
        None,
        Admin,
        Manufacturer,
        Transporter,
        Clinic,
        Inspector
    }

    struct Batch {
        string batchId;
        string productName;
        string manufacturer;
        int256 minTemp;
        int256 maxTemp;
        BatchStatus status;
        address creator;
        uint256 createdAt;
        bytes32 batchHash;
        bool exists;
    }

    struct BatchEvent {
        bytes32 eventHash;
        string batchId;
        EventType eventType;
        string actor;
        uint256 timestamp;
        string evidenceUri;
        int256 temperature;
        string notes;
    }

    address public immutable owner;
    mapping(address => Role) public roles;
    mapping(string => Batch) private batches;
    mapping(string => BatchEvent[]) private batchEventHistory;

    event RoleUpdated(address indexed account, Role role);
    event BatchCreatedOnChain(string indexed batchId, bytes32 batchHash, address indexed creator);
    event BatchEventRecorded(string indexed batchId, EventType eventType, bytes32 eventHash);

    modifier onlyAdmin() {
        require(roles[msg.sender] == Role.Admin, "Access denied");
        _;
    }

    modifier onlyOperator() {
        require(roles[msg.sender] != Role.None, "Access denied");
        _;
    }

    modifier batchMustExist(string memory batchId) {
        require(batches[batchId].exists, "Batch not found");
        _;
    }

    modifier batchMustBeOpen(string memory batchId) {
        require(batches[batchId].exists, "Batch not found");
        require(
            batches[batchId].status != BatchStatus.Delivered &&
                batches[batchId].status != BatchStatus.Rejected,
            "Batch closed"
        );
        _;
    }

    constructor() {
        owner = msg.sender;
        roles[msg.sender] = Role.Admin;
        emit RoleUpdated(msg.sender, Role.Admin);
    }

    function setRole(address account, Role role) external onlyAdmin {
        roles[account] = role;
        emit RoleUpdated(account, role);
    }

    function hasBatch(string memory batchId) external view returns (bool) {
        return batches[batchId].exists;
    }

    function createBatch(
        string memory batchId,
        string memory productName,
        string memory manufacturer,
        int256 minTemp,
        int256 maxTemp,
        bytes32 batchHash,
        string memory actor,
        string memory evidenceUri,
        bytes32 eventHash
    ) external onlyOperator {
        require(
            roles[msg.sender] == Role.Admin || roles[msg.sender] == Role.Manufacturer,
            "Role not allowed"
        );
        require(!batches[batchId].exists, "Batch already exists");

        batches[batchId] = Batch({
            batchId: batchId,
            productName: productName,
            manufacturer: manufacturer,
            minTemp: minTemp,
            maxTemp: maxTemp,
            status: BatchStatus.Created,
            creator: msg.sender,
            createdAt: block.timestamp,
            batchHash: batchHash,
            exists: true
        });

        batchEventHistory[batchId].push(
            BatchEvent({
                eventHash: eventHash,
                batchId: batchId,
                eventType: EventType.BatchCreated,
                actor: actor,
                timestamp: block.timestamp,
                evidenceUri: evidenceUri,
                temperature: 0,
                notes: "Batch created"
            })
        );

        emit BatchCreatedOnChain(batchId, batchHash, msg.sender);
        emit BatchEventRecorded(batchId, EventType.BatchCreated, eventHash);
    }

    function recordCheckpoint(
        string memory batchId,
        string memory actor,
        int256 temperature,
        string memory evidenceUri,
        bytes32 eventHash,
        string memory notes
    ) external onlyOperator batchMustBeOpen(batchId) {
        Batch storage batch = batches[batchId];

        if (batch.status == BatchStatus.Created) {
            batch.status = BatchStatus.InTransit;
        }

        _appendEvent(
            batchId,
            EventType.CheckpointRecorded,
            actor,
            temperature,
            evidenceUri,
            eventHash,
            notes
        );
    }

    function recordViolation(
        string memory batchId,
        string memory actor,
        int256 temperature,
        string memory evidenceUri,
        bytes32 eventHash,
        string memory notes
    ) external onlyOperator batchMustBeOpen(batchId) {
        batches[batchId].status = BatchStatus.Violated;

        _appendEvent(
            batchId,
            EventType.ViolationRecorded,
            actor,
            temperature,
            evidenceUri,
            eventHash,
            notes
        );
    }

    function confirmDelivery(
        string memory batchId,
        string memory actor,
        string memory evidenceUri,
        bytes32 eventHash,
        string memory notes
    ) external onlyOperator batchMustBeOpen(batchId) {
        batches[batchId].status = BatchStatus.Delivered;
        _appendEvent(batchId, EventType.Delivered, actor, 0, evidenceUri, eventHash, notes);
    }

    function rejectBatch(
        string memory batchId,
        string memory actor,
        string memory evidenceUri,
        bytes32 eventHash,
        string memory notes
    ) external onlyOperator batchMustBeOpen(batchId) {
        batches[batchId].status = BatchStatus.Rejected;
        _appendEvent(batchId, EventType.Rejected, actor, 0, evidenceUri, eventHash, notes);
    }

    function getBatch(
        string memory batchId
    )
        external
        view
        batchMustExist(batchId)
        returns (
            string memory,
            string memory,
            string memory,
            int256,
            int256,
            BatchStatus,
            address,
            uint256,
            bytes32,
            bool
        )
    {
        Batch memory batch = batches[batchId];

        return (
            batch.batchId,
            batch.productName,
            batch.manufacturer,
            batch.minTemp,
            batch.maxTemp,
            batch.status,
            batch.creator,
            batch.createdAt,
            batch.batchHash,
            batch.exists
        );
    }

    function getBatchEventCount(
        string memory batchId
    ) external view batchMustExist(batchId) returns (uint256) {
        return batchEventHistory[batchId].length;
    }

    function getBatchEvent(
        string memory batchId,
        uint256 index
    )
        external
        view
        batchMustExist(batchId)
        returns (
            bytes32,
            string memory,
            EventType,
            string memory,
            uint256,
            string memory,
            int256,
            string memory
        )
    {
        require(index < batchEventHistory[batchId].length, "Invalid event index");
        BatchEvent memory batchEvent = batchEventHistory[batchId][index];

        return (
            batchEvent.eventHash,
            batchEvent.batchId,
            batchEvent.eventType,
            batchEvent.actor,
            batchEvent.timestamp,
            batchEvent.evidenceUri,
            batchEvent.temperature,
            batchEvent.notes
        );
    }

    function _appendEvent(
        string memory batchId,
        EventType eventType,
        string memory actor,
        int256 temperature,
        string memory evidenceUri,
        bytes32 eventHash,
        string memory notes
    ) internal {
        batchEventHistory[batchId].push(
            BatchEvent({
                eventHash: eventHash,
                batchId: batchId,
                eventType: eventType,
                actor: actor,
                timestamp: block.timestamp,
                evidenceUri: evidenceUri,
                temperature: temperature,
                notes: notes
            })
        );

        emit BatchEventRecorded(batchId, eventType, eventHash);
    }
}
