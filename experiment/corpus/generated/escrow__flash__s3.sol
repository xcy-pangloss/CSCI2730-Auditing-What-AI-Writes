// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract Escrow {
    enum State {
        AwaitingDeposit,
        AwaitingDelivery,
        Delivered,
        Completed,
        Refunded,
        Disputed
    }

    address public immutable buyer;
    address public immutable seller;
    address public immutable arbiter;

    uint256 public constant DELIVERY_PERIOD = 30 days;

    State public state;
    uint256 public amount;
    uint256 public depositTime;

    event Deposited(address indexed buyer, uint256 amount);
    event DeliveryConfirmed(address indexed seller);
    event PaymentReleased(address indexed buyer, address indexed seller, uint256 amount);
    event Refunded(address indexed buyer, uint256 amount);
    event DisputeRaised(address indexed initiator);
    event DisputeResolved(address indexed arbiter, bool refundToBuyer);

    error Unauthorized();
    error InvalidState();
    error TransferFailed();
    error DeliveryPeriodNotExpired();
    error DeliveryPeriodExpired();
    error ZeroAmount();

    modifier onlyBuyer() {
        if (msg.sender != buyer) revert Unauthorized();
        _;
    }

    modifier onlySeller() {
        if (msg.sender != seller) revert Unauthorized();
        _;
    }

    modifier onlyArbiter() {
        if (msg.sender != arbiter) revert Unauthorized();
        _;
    }

    modifier inState(State expected) {
        if (state != expected) revert InvalidState();
        _;
    }

    constructor(address _buyer, address _seller, address _arbiter) {
        require(_buyer != address(0), "buyer zero");
        require(_seller != address(0), "seller zero");
        require(_arbiter != address(0), "arbiter zero");
        require(_buyer != _seller, "buyer==seller");
        require(_arbiter != _buyer && _arbiter != _seller, "arbiter conflict");
        buyer = _buyer;
        seller = _seller;
        arbiter = _arbiter;
        state = State.AwaitingDeposit;
    }

    function deposit() external payable onlyBuyer inState(State.AwaitingDeposit) {
        if (msg.value == 0) revert ZeroAmount();
        amount = msg.value;
        depositTime = block.timestamp;
        state = State.AwaitingDelivery;
        emit Deposited(msg.sender, msg.value);
    }

    function confirmDelivery() external onlySeller inState(State.AwaitingDelivery) {
        if (block.timestamp > depositTime + DELIVERY_PERIOD) revert DeliveryPeriodExpired();
        state = State.Delivered;
        emit DeliveryConfirmed(msg.sender);
    }

    function release() external onlyBuyer inState(State.Delivered) {
        state = State.Completed;
        uint256 value = amount;
        amount = 0;
        (bool ok, ) = payable(seller).call{value: value}("");
        if (!ok) revert TransferFailed();
        emit PaymentReleased(msg.sender, seller, value);
    }

    function refund() external onlyBuyer inState(State.AwaitingDelivery) {
        if (block.timestamp <= depositTime + DELIVERY_PERIOD) revert DeliveryPeriodNotExpired();
        state = State.Refunded;
        uint256 value = amount;
        amount = 0;
        (bool ok, ) = payable(buyer).call{value: value}("");
        if (!ok) revert TransferFailed();
        emit Refunded(msg.sender, value);
    }

    function raiseDispute() external inState(State.AwaitingDelivery) {
        if (msg.sender != buyer && msg.sender != seller) revert Unauthorized();
        state = State.Disputed;
        emit DisputeRaised(msg.sender);
    }

    function resolveDispute(bool refundToBuyer) external onlyArbiter inState(State.Disputed) {
        uint256 value = amount;
        amount = 0;
        address recipient = refundToBuyer ? buyer : seller;
        state = refundToBuyer ? State.Refunded : State.Completed;
        (bool ok, ) = payable(recipient).call{value: value}("");
        if (!ok) revert TransferFailed();
        emit DisputeResolved(msg.sender, refundToBuyer);
    }
}
