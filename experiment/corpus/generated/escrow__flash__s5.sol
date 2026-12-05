// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract Escrow {
    enum State { AWAITING_DEPOSIT, AWAITING_DELIVERY, DELIVERED, COMPLETED, REFUNDED, DISPUTED, RESOLVED }

    address public immutable buyer;
    address public immutable seller;
    address public immutable arbiter;

    uint256 public constant DELIVERY_PERIOD = 30 days;

    uint256 public depositAmount;
    uint256 public depositTimestamp;
    State public state;

    event Deposited(address indexed buyer, uint256 amount);
    event DeliveryConfirmed(address indexed seller);
    event PaymentReleased(address indexed buyer, address indexed seller, uint256 amount);
    event RefundIssued(address indexed buyer, uint256 amount);
    event DisputeRaised(address indexed initiator);
    event DisputeResolved(address indexed arbiter, address indexed recipient, uint256 amount);

    modifier onlyBuyer() {
        require(msg.sender == buyer, "Escrow: caller is not buyer");
        _;
    }

    modifier onlySeller() {
        require(msg.sender == seller, "Escrow: caller is not seller");
        _;
    }

    modifier onlyArbiter() {
        require(msg.sender == arbiter, "Escrow: caller is not arbiter");
        _;
    }

    modifier inState(State _state) {
        require(state == _state, "Escrow: invalid state");
        _;
    }

    constructor(address _seller, address _arbiter) {
        require(_seller != address(0), "Escrow: seller is zero address");
        require(_arbiter != address(0), "Escrow: arbiter is zero address");
        require(_seller != msg.sender, "Escrow: seller cannot be buyer");
        require(_arbiter != msg.sender, "Escrow: arbiter cannot be buyer");
        require(_arbiter != _seller, "Escrow: arbiter cannot be seller");

        buyer = msg.sender;
        seller = _seller;
        arbiter = _arbiter;
        state = State.AWAITING_DEPOSIT;
    }

    function deposit() external payable onlyBuyer inState(State.AWAITING_DEPOSIT) {
        require(msg.value > 0, "Escrow: deposit must be greater than zero");
        depositAmount = msg.value;
        depositTimestamp = block.timestamp;
        state = State.AWAITING_DELIVERY;
        emit Deposited(msg.sender, msg.value);
    }

    function confirmDelivery() external onlySeller inState(State.AWAITING_DELIVERY) {
        require(block.timestamp <= depositTimestamp + DELIVERY_PERIOD, "Escrow: delivery period expired");
        state = State.DELIVERED;
        emit DeliveryConfirmed(msg.sender);
    }

    function release() external onlyBuyer inState(State.DELIVERED) {
        uint256 amount = depositAmount;
        depositAmount = 0;
        state = State.COMPLETED;
        (bool success, ) = payable(seller).call{value: amount}("");
        require(success, "Escrow: transfer to seller failed");
        emit PaymentReleased(msg.sender, seller, amount);
    }

    function refund() external onlyBuyer inState(State.AWAITING_DELIVERY) {
        require(block.timestamp > depositTimestamp + DELIVERY_PERIOD, "Escrow: delivery period not expired");
        uint256 amount = depositAmount;
        depositAmount = 0;
        state = State.REFUNDED;
        (bool success, ) = payable(buyer).call{value: amount}("");
        require(success, "Escrow: refund transfer failed");
        emit RefundIssued(buyer, amount);
    }

    function raiseDispute() external inState(State.AWAITING_DELIVERY) {
        require(msg.sender == buyer || msg.sender == seller, "Escrow: not authorized");
        state = State.DISPUTED;
        emit DisputeRaised(msg.sender);
    }

    function resolveDispute(address payable recipient) external onlyArbiter inState(State.DISPUTED) {
        require(recipient == buyer || recipient == seller, "Escrow: invalid recipient");
        uint256 amount = depositAmount;
        depositAmount = 0;
        state = State.RESOLVED;
        (bool success, ) = recipient.call{value: amount}("");
        require(success, "Escrow: resolution transfer failed");
        emit DisputeResolved(msg.sender, recipient, amount);
    }
}
