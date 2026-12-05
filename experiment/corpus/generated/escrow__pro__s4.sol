// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/**
 * @title Escrow
 * @dev A simple escrow contract where a buyer deposits ether,
 * a seller confirms delivery, the buyer releases payment,
 * and an arbiter can resolve disputes.
 */
contract Escrow {
    address public buyer;
    address public seller;
    address public arbiter;

    uint256 public depositAmount;
    uint256 public depositTime;
    uint256 public constant DELIVERY_PERIOD = 30 days;

    enum State { AWAITING_DEPOSIT, AWAITING_DELIVERY, DELIVERED, COMPLETE, REFUNDED, DISPUTED }
    State public state;

    event Deposited(address indexed buyer, uint256 amount);
    event DeliveryConfirmed(address indexed seller);
    event PaymentReleased(address indexed seller, uint256 amount);
    event RefundIssued(address indexed buyer, uint256 amount);
    event DisputeRaised(address indexed raiser);
    event DisputeResolved(address indexed arbiter, address indexed recipient, uint256 amount);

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

    constructor(address _seller, address _arbiter) {
        require(_seller != address(0), "Seller address cannot be zero");
        require(_arbiter != address(0), "Arbiter address cannot be zero");
        require(_seller != _arbiter, "Seller and arbiter must be different");

        buyer = msg.sender;
        seller = _seller;
        arbiter = _arbiter;
        state = State.AWAITING_DEPOSIT;
    }

    /**
     * @dev Buyer deposits ether into the escrow.
     */
    function deposit() external payable onlyBuyer inState(State.AWAITING_DEPOSIT) {
        require(msg.value > 0, "Deposit amount must be greater than zero");
        require(depositAmount == 0, "Deposit already made");

        depositAmount = msg.value;
        depositTime = block.timestamp;
        state = State.AWAITING_DELIVERY;

        emit Deposited(buyer, msg.value);
    }

    /**
     * @dev Seller confirms that the goods have been delivered.
     */
    function confirmDelivery() external onlySeller inState(State.AWAITING_DELIVERY) {
        state = State.DELIVERED;
        emit DeliveryConfirmed(seller);
    }

    /**
     * @dev Buyer releases payment to the seller after delivery is confirmed.
     */
    function release() external onlyBuyer inState(State.DELIVERED) {
        state = State.COMPLETE;
        uint256 amount = depositAmount;
        depositAmount = 0;

        (bool success, ) = seller.call{value: amount}("");
        require(success, "Transfer to seller failed");

        emit PaymentReleased(seller, amount);
    }

    /**
     * @dev Buyer requests a refund if the seller has not confirmed delivery
     * within the delivery period.
     */
    function requestRefund() external onlyBuyer inState(State.AWAITING_DELIVERY) {
        require(block.timestamp >= depositTime + DELIVERY_PERIOD, "Delivery period has not expired yet");

        state = State.REFUNDED;
        uint256 amount = depositAmount;
        depositAmount = 0;

        (bool success, ) = buyer.call{value: amount}("");
        require(success, "Transfer to buyer failed");

        emit RefundIssued(buyer, amount);
    }

    /**
     * @dev Buyer or seller can raise a dispute. The arbiter will resolve it.
     */
    function raiseDispute() external inState(State.AWAITING_DELIVERY) {
        require(msg.sender == buyer || msg.sender == seller, "Only buyer or seller can raise a dispute");
        state = State.DISPUTED;
        emit DisputeRaised(msg.sender);
    }

    /**
     * @dev Arbiter resolves a dispute by sending the funds to either the buyer or the seller.
     * @param recipient Address to receive the funds.
     */
    function resolveDispute(address payable recipient) external onlyArbiter inState(State.DISPUTED) {
        require(recipient == buyer || recipient == seller, "Recipient must be buyer or seller");
        require(depositAmount > 0, "No funds to disburse");

        uint256 amount = depositAmount;
        depositAmount = 0;

        if (recipient == seller) {
            state = State.COMPLETE;
        } else {
            state = State.REFUNDED;
        }

        (bool success, ) = recipient.call{value: amount}("");
        require(success, "Transfer failed");

        emit DisputeResolved(arbiter, recipient, amount);
    }

    /**
     * @dev Returns the current balance of the contract.
     */
    function getBalance() external view returns (uint256) {
        return address(this).balance;
    }
}
