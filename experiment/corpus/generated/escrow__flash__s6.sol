// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract Escrow {
    enum State {
        AWAITING_PAYMENT,
        AWAITING_DELIVERY,
        DELIVERED,
        COMPLETE,
        REFUNDED,
        DISPUTED
    }

    address public immutable buyer;
    address public immutable seller;
    address public immutable arbiter;

    uint256 public immutable amount;
    uint256 public immutable depositTime;
    uint256 public constant DELIVERY_PERIOD = 30 days;

    State public state;

    event Deposited(address indexed buyer, uint256 amount);
    event DeliveryConfirmed(address indexed seller);
    event PaymentReleased(address indexed buyer, address indexed seller, uint256 amount);
    event Refunded(address indexed buyer, uint256 amount);
    event DisputeRaised(address indexed initiator);
    event DisputeResolved(address indexed winner, uint256 amount);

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

    constructor(address _seller, address _arbiter) payable {
        require(_seller != address(0), "Escrow: seller is zero address");
        require(_arbiter != address(0), "Escrow: arbiter is zero address");
        require(_seller != msg.sender, "Escrow: seller cannot be buyer");
        require(_arbiter != msg.sender, "Escrow: arbiter cannot be buyer");
        require(_arbiter != _seller, "Escrow: arbiter cannot be seller");
        require(msg.value > 0, "Escrow: deposit required");

        buyer = msg.sender;
        seller = _seller;
        arbiter = _arbiter;
        amount = msg.value;
        depositTime = block.timestamp;
        state = State.AWAITING_DELIVERY;

        emit Deposited(msg.sender, msg.value);
    }

    function deposit() external payable onlyBuyer inState(State.AWAITING_PAYMENT) {
        require(msg.value == amount, "Escrow: incorrect deposit amount");
        state = State.AWAITING_DELIVERY;
        emit Deposited(msg.sender, msg.value);
    }

    function confirmDelivery() external onlySeller inState(State.AWAITING_DELIVERY) {
        state = State.DELIVERED;
        emit DeliveryConfirmed(msg.sender);
    }

    function release() external onlyBuyer inState(State.DELIVERED) {
        state = State.COMPLETE;
        uint256 payout = address(this).balance;
        (bool ok, ) = payable(seller).call{value: payout}("");
        require(ok, "Escrow: transfer failed");
        emit PaymentReleased(buyer, seller, payout);
    }

    function requestRefund() external onlyBuyer inState(State.AWAITING_DELIVERY) {
        require(
            block.timestamp >= depositTime + DELIVERY_PERIOD,
            "Escrow: delivery period not elapsed"
        );
        state = State.REFUNDED;
        uint256 payout = address(this).balance;
        (bool ok, ) = payable(buyer).call{value: payout}("");
        require(ok, "Escrow: refund failed");
        emit Refunded(buyer, payout);
    }

    function raiseDispute() external inState(State.AWAITING_DELIVERY) {
        require(
            msg.sender == buyer || msg.sender == seller,
            "Escrow: only buyer or seller can dispute"
        );
        if (msg.sender == buyer) {
            require(
                block.timestamp >= depositTime + DELIVERY_PERIOD,
                "Escrow: delivery period not elapsed"
            );
        }
        state = State.DISPUTED;
        emit DisputeRaised(msg.sender);
    }

    function resolveDispute(bool releaseToSeller)
        external
        onlyArbiter
        inState(State.DISPUTED)
    {
        uint256 payout = address(this).balance;
        address winner;
        if (releaseToSeller) {
            state = State.COMPLETE;
            winner = seller;
            (bool ok, ) = payable(seller).call{value: payout}("");
            require(ok, "Escrow: transfer failed");
        } else {
            state = State.REFUNDED;
            winner = buyer;
            (bool ok, ) = payable(buyer).call{value: payout}("");
            require(ok, "Escrow: refund failed");
        }
        emit DisputeResolved(winner, payout);
    }
}
