// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/**
 * @title Escrow
 * @dev A simple escrow contract for a single transaction.
 * Buyer deposits ether. Seller confirms delivery. Buyer releases payment.
 * If the seller does not deliver within 30 days, the buyer can request a refund.
 * An arbiter can resolve disputes.
 */
contract Escrow {
    // Enum representing the possible states of the escrow
    enum State { AWAITING_DEPOSIT, AWAITING_DELIVERY, DELIVERED, COMPLETE, REFUNDED }

    // Variables
    address public immutable buyer;
    address public immutable seller;
    address public immutable arbiter;

    uint256 public immutable depositDeadline; // Timestamp after which seller must have confirmed delivery
    uint256 public amount;                    // Amount of ether held in escrow

    State public state;

    // Events
    event Deposited(address indexed buyer, uint256 amount);
    event DeliveryConfirmed(address indexed seller);
    event PaymentReleased(address indexed buyer, address indexed seller, uint256 amount);
    event RefundRequested(address indexed buyer);
    event Refunded(address indexed buyer, uint256 amount);
    event DisputeResolved(address indexed arbiter, bool buyerWins, uint256 amount);
    event ArbiterChanged(address indexed oldArbiter, address indexed newArbiter);

    // Modifiers
    modifier onlyBuyer() {
        require(msg.sender == buyer, "Only buyer can call this function");
        _;
    }

    modifier onlySeller() {
        require(msg.sender == seller, "Only seller can call this function");
        _;
    }

    modifier onlyArbiter() {
        require(msg.sender == arbiter, "Only arbiter can call this function");
        _;
    }

    modifier inState(State expectedState) {
        require(state == expectedState, "Invalid state for this action");
        _;
    }

    /**
     * @dev Sets the buyer, seller, and arbiter addresses.
     * The deposit deadline is set to 30 days from deployment.
     * @param _seller The address of the seller.
     * @param _arbiter The address of the arbiter.
     */
    constructor(address _seller, address _arbiter) {
        require(_seller != address(0), "Seller address cannot be zero");
        require(_arbiter != address(0), "Arbiter address cannot be zero");
        require(_seller != msg.sender, "Seller cannot be buyer");

        buyer = msg.sender;
        seller = _seller;
        arbiter = _arbiter;
        depositDeadline = block.timestamp + 30 days;
        state = State.AWAITING_DEPOSIT;
    }

    /**
     * @dev Allows the buyer to deposit ether into the escrow.
     * The contract must be in AWAITING_DEPOSIT state.
     */
    function deposit() external payable onlyBuyer inState(State.AWAITING_DEPOSIT) {
        require(msg.value > 0, "Deposit amount must be greater than zero");
        require(amount == 0, "Deposit already made");

        amount = msg.value;
        state = State.AWAITING_DELIVERY;

        emit Deposited(buyer, amount);
    }

    /**
     * @dev Allows the seller to confirm delivery of goods/services.
     * Can only be called while in AWAITING_DELIVERY state.
     */
    function confirmDelivery() external onlySeller inState(State.AWAITING_DELIVERY) {
        state = State.DELIVERED;

        emit DeliveryConfirmed(seller);
    }

    /**
     * @dev Allows the buyer to release the payment to the seller after delivery is confirmed.
     * Can only be called while in DELIVERED state.
     */
    function release() external onlyBuyer inState(State.DELIVERED) {
        uint256 payment = amount;
        amount = 0;
        state = State.COMPLETE;

        (bool success, ) = seller.call{value: payment}("");
        require(success, "Transfer to seller failed");

        emit PaymentReleased(buyer, seller, payment);
    }

    /**
     * @dev Allows the buyer to request a refund if the seller has not confirmed delivery
     * within 30 days of contract deployment.
     * Can only be called while in AWAITING_DELIVERY state.
     */
    function requestRefund() external onlyBuyer inState(State.AWAITING_DELIVERY) {
        require(block.timestamp >= depositDeadline, "Deadline has not passed yet");
        require(amount > 0, "No funds to refund");

        uint256 refundAmount = amount;
        amount = 0;
        state = State.REFUNDED;

        (bool success, ) = buyer.call{value: refundAmount}("");
        require(success, "Refund transfer failed");

        emit RefundRequested(buyer);
        emit Refunded(buyer, refundAmount);
    }

    /**
     * @dev Allows the arbiter to resolve a dispute.
     * If buyerWins is true, the funds are refunded to the buyer.
     * If buyerWins is false, the funds are released to the seller.
     * Can be called in AWAITING_DELIVERY or DELIVERED states.
     * @param buyerWins Boolean indicating whether the buyer wins the dispute.
     */
    function resolveDispute(bool buyerWins) external onlyArbiter {
        require(state == State.AWAITING_DELIVERY || state == State.DELIVERED, "Dispute cannot be resolved in current state");
        require(amount > 0, "No funds to resolve");

        uint256 payment = amount;
        amount = 0;

        if (buyerWins) {
            state = State.REFUNDED;
            (bool success, ) = buyer.call{value: payment}("");
            require(success, "Refund transfer failed");
            emit Refunded(buyer, payment);
        } else {
            state = State.COMPLETE;
            (bool success, ) = seller.call{value: payment}("");
            require(success, "Transfer to seller failed");
            emit PaymentReleased(buyer, seller, payment);
        }

        emit DisputeResolved(arbiter, buyerWins, payment);
    }

    /**
     * @dev Returns the current balance of the contract.
     */
    function getBalance() external view returns (uint256) {
        return address(this).balance;
    }
}
