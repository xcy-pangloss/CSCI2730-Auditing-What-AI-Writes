// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract Escrow {
    enum State {
        AWAITING_DEPOSIT,
        AWAITING_DELIVERY,
        DELIVERED,
        COMPLETED,
        REFUNDED,
        DISPUTED,
        RESOLVED
    }

    address public immutable buyer;
    address public immutable seller;
    address public immutable arbiter;

    uint256 public constant DELIVERY_PERIOD = 30 days;

    uint256 public amount;
    uint256 public depositTime;
    State public state;

    event Deposited(address indexed buyer, uint256 amount);
    event DeliveryConfirmed(address indexed seller);
    event PaymentReleased(address indexed buyer, address indexed seller, uint256 amount);
    event Refunded(address indexed buyer, uint256 amount);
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

    modifier inState(State expected) {
        require(state == expected, "Escrow: invalid state");
        _;
    }

    constructor(address _buyer, address _seller, address _arbiter) {
        require(_buyer != address(0), "Escrow: buyer is zero address");
        require(_seller != address(0), "Escrow: seller is zero address");
        require(_arbiter != address(0), "Escrow: arbiter is zero address");
        require(_buyer != _seller, "Escrow: buyer equals seller");
        require(_arbiter != _buyer && _arbiter != _seller, "Escrow: arbiter conflicts with party");

        buyer = _buyer;
        seller = _seller;
        arbiter = _arbiter;
        state = State.AWAITING_DEPOSIT;
    }

    function deposit() external payable onlyBuyer inState(State.AWAITING_DEPOSIT) {
        require(msg.value > 0, "Escrow: deposit must be greater than zero");
        amount = msg.value;
        depositTime = block.timestamp;
        state = State.AWAITING_DELIVERY;
        emit Deposited(msg.sender, msg.value);
    }

    function confirmDelivery() external onlySeller inState(State.AWAITING_DELIVERY) {
        state = State.DELIVERED;
        emit DeliveryConfirmed(msg.sender);
    }

    function release() external onlyBuyer inState(State.DELIVERED) {
        uint256 payout = amount;
        amount = 0;
        state = State.COMPLETED;
        (bool success, ) = payable(seller).call{value: payout}("");
        require(success, "Escrow: transfer to seller failed");
        emit PaymentReleased(buyer, seller, payout);
    }

    function requestRefund() external onlyBuyer inState(State.AWAITING_DELIVERY) {
        require(block.timestamp >= depositTime + DELIVERY_PERIOD, "Escrow: delivery period not elapsed");
        uint256 payout = amount;
        amount = 0;
        state = State.REFUNDED;
        (bool success, ) = payable(buyer).call{value: payout}("");
        require(success, "Escrow: refund failed");
        emit Refunded(buyer, payout);
    }

    function raiseDispute() external inState(State.AWAITING_DELIVERY) {
        require(msg.sender == buyer || msg.sender == seller, "Escrow: only parties can dispute");
        state = State.DISPUTED;
        emit DisputeRaised(msg.sender);
    }

    function resolveDispute(address payable recipient) external onlyArbiter inState(State.DISPUTED) {
        require(recipient == buyer || recipient == seller, "Escrow: invalid recipient");
        uint256 payout = amount;
        amount = 0;
        state = State.RESOLVED;
        (bool success, ) = recipient.call{value: payout}("");
        require(success, "Escrow: transfer failed");
        emit DisputeResolved(msg.sender, recipient, payout);
    }
}
